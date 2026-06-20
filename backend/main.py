"""FastAPI backend.

Endpoints the React dashboard uses:

  POST /emails/process        run an email through the agent
  GET  /emails?category=...   list emails (optionally by category)
  GET  /categories            counts per category (for the sidebar)
  POST /emails/{id}/approve   resume the paused graph -> approved, then send
  POST /emails/{id}/edit      save the edited draft -> moves it to Drafts
  POST /emails/{id}/move      move to a folder (sent/drafts/trash/archive/snoozed/inbox)
  POST /emails/{id}/star      toggle the starred flag
  POST /emails/{id}/restore   put a trashed/handled email back to pending_review

Each email gets a thread_id. Emails PAUSE inside the agent (saved in Mongo by
the checkpointer); approve resumes the graph from that point.
"""

import uuid

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import store
from agent import process_email, resume_email
from config import logger

app = FastAPI(title="NIGERIAN MINING CADASTRE EMAIL AGENT")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Folders a mail can live in (mirrors the dashboard's sub-folders).
VALID_FOLDERS = {"inbox", "starred", "snoozed", "sent", "drafts", "trash", "archive"}


class IncomingEmail(BaseModel):
    sender: str
    name: str | None = ""        # optional: the poller does not send a name
    subject: str
    body: str


class DraftEdit(BaseModel):
    draft: str


class FolderMove(BaseModel):
    folder: str


@app.post("/emails/process")
def process(email: IncomingEmail):
    """Run the agent. Everything currently pauses for human review."""
    try:
        thread_id = uuid.uuid4().hex
        result = process_email(
            email.sender, email.name or "", email.subject, email.body, thread_id
        )
        record = {
            "thread_id": thread_id,
            "sender": email.sender,
            "name": email.name or "",
            "subject": email.subject,
            "body": email.body,
            "category": result.get("category"),
            "draft": result.get("draft", ""),
            "requires_approval": result.get("requires_approval", False),
            "status": result.get("status"),
            "replied_at": result.get("replied_at"),
            "error": result.get("error"),
        }
        return store.save_email(record)
    except Exception:
        logger.exception("Failed to process incoming email")
        raise HTTPException(status_code=500, detail="Processing failed")


@app.get("/emails")
def get_emails(category: str | None = None):
    return store.list_emails(category)


@app.get("/categories")
def get_categories():
    return store.category_counts()


@app.post("/emails/{email_id}/approve")
def approve(email_id: str):
    """Resume the paused graph as approved, then send the reply."""
    record = store.get_email(email_id)
    if not record:
        raise HTTPException(status_code=404, detail="Email not found")
    try:
        resume_email(record["thread_id"], "approve", record.get("draft"))
    except Exception:
        logger.exception("Resume-on-approve failed for %s", email_id)
        raise HTTPException(status_code=500, detail="Could not approve email")
    # TODO: call your Gmail send function here with record["draft"].
    logger.info("APPROVED & sent: %s", email_id)
    return store.update_email(email_id, {"status": "sent", "folder": "sent"})


@app.post("/emails/{email_id}/edit")
def edit(email_id: str, body: DraftEdit):
    """Save edit -> keep the new draft text AND move the email to Drafts."""
    if not store.get_email(email_id):
        raise HTTPException(status_code=404, detail="Email not found")
    return store.update_email(email_id, {"draft": body.draft, "folder": "drafts"})


@app.post("/emails/{email_id}/move")
def move(email_id: str, body: FolderMove):
    """Move an email into a folder (archive / trash / snoozed / inbox / ...)."""
    if body.folder not in VALID_FOLDERS:
        raise HTTPException(status_code=400, detail="Unknown folder")
    if not store.get_email(email_id):
        raise HTTPException(status_code=404, detail="Email not found")
    logger.info("MOVE %s -> %s", email_id, body.folder)
    return store.update_email(email_id, {"folder": body.folder})


@app.post("/emails/{email_id}/star")
def star(email_id: str):
    """Toggle the starred flag."""
    record = store.get_email(email_id)
    if not record:
        raise HTTPException(status_code=404, detail="Email not found")
    return store.update_email(email_id, {"starred": not record.get("starred", False)})


@app.post("/emails/{email_id}/restore")
def restore(email_id: str):
    if not store.get_email(email_id):
        raise HTTPException(status_code=404, detail="Email not found")
    return store.update_email(email_id, {"status": "pending_review", "folder": "inbox"})


@app.get("/")
def health():
    return {"status": "ok"}
