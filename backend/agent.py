"""The AI agent (LangGraph) with a MongoDB checkpointer.

Flow:
    classify -> gather_context (RAG + official website) -> draft
             -> policy_gate -> human_review (PAUSES)  OR  auto_send

The policy gate is plain PYTHON, so "high-risk never auto-sends" is a hard
rule. High-risk emails hit human_review, which calls interrupt() — the graph
SAVES its state to MongoDB and pauses. When an officer approves/rejects from
the dashboard, main.py resumes the graph from exactly that point.
"""
from dotenv import load_dotenv
load_dotenv()
import os
import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from langgraph.checkpoint.mongodb import MongoDBSaver
from pymongo import MongoClient
from datetime import datetime, timezone, timedelta


import rag
import web_tool
from categories import RAG_CATEGORIES, VALID_CATEGORIES, Category
from config import logger, settings
from llm import ask

HIGH_RISK_CATEGORIES = {
    Category.DISPUTE_COMPLAINT.value,
    Category.NEW_APPLICATION.value,
    Category.TRANSFER_ASSIGNMENT.value,
    Category.RELINQUISHMENT.value,
    Category.COMPLIANCE_REPORT.value,
}

WEB_CATEGORIES = {
    Category.APPLICATION_STATUS.value,
    Category.GENERAL_ENQUIRY.value,
    Category.FEE_PAYMENT.value,
}

OFFICIAL_URL = os.getenv("OFFICIAL_URL")
WAT = timezone(timedelta(hours=1))

class State(TypedDict, total=False):
    sender: str
    name: str | None = None
    subject: str
    body: str
    category: str
    context: str
    draft: str
    requires_approval: bool
    status: str
    error: str


def extract_name(sender: str) -> str:
    """Pull a first name from the sender, or '' if it's a role/unknown address."""
    if not sender:
        return ""
    m = re.match(r'\s*"?([^"<]+?)"?\s*<', sender)   # "Tunde Bakare <...>"
    if m and "@" not in m.group(1):
        name = m.group(1).strip().split()[0]
        if len(name) > 1:
            return name
    local = sender.split("@")[0]
    if local.lower() in {"info", "support", "admin", "contact", "noreply",
                         "no-reply", "accounts", "sales", "hello", "office"}:
        return ""
    first = re.split(r"[._-]", local)[0]
    return first.capitalize() if first.isalpha() and len(first) > 1 else ""


# --- classify ---------------------------------------------------------------
_CLASSIFY_SYSTEM = (
    "You classify emails for a government Mining Cadastre Office. Reply with "
    "ONLY one of these category words:\n" + ", ".join(VALID_CATEGORIES)
)


def classify(state: State) -> State:
    email = f"Subject: {state.get('subject','')}\n\n{state.get('body','')}"
    try:
        raw = ask(_CLASSIFY_SYSTEM, email).lower().strip().strip(".")
        if raw in VALID_CATEGORIES:
            state["category"] = raw
        else:
            # Model added extra words; pick the first known category it mentions.
            match = next((c for c in VALID_CATEGORIES if c in raw), None)
            state["category"] = match or Category.OTHER.value
        logger.info("Classified as %s", state["category"])
    except Exception:
        logger.exception("Classification failed; defaulting to 'other'")
        state["category"] = Category.OTHER.value
        state["error"] = "classification_failed"
    return state


# --- gather context (RAG + official website) --------------------------------
def gather_context(state: State) -> State:
    category = state.get("category")
    query = f"{state.get('subject','')} {state.get('body','')}"
    parts = []
    if category in RAG_CATEGORIES:
        parts.append(rag.search(query))
    if category in WEB_CATEGORIES:
        parts.append(web_tool.fetch_official(OFFICIAL_URL))
    state["context"] = "\n\n".join(p for p in parts if p)
    return state


# --- draft ------------------------------------------------------------------
_DRAFT_SYSTEM = (
    "You draft polite, professional reply emails for a government Mining "
    "Cadastre Office. Use only the reference context provided. If unsure, say "
    "a cadastre officer will follow up. Never invent statuses, fees, or legal "
    "outcomes. Sign off only as 'Mining Cadastre Office'. Do NOT include any "
    "placeholder in square brackets such as [Your Name], [Position], [Date] or "
    "[Title] — write the final text with no placeholders."
)


def _clean_draft(text: str) -> str:
    """Strip any leftover [bracketed] placeholders the model may still emit."""
    if not text:
        return text
    text = re.sub(r"\[[^\]]*\]", "", text)      # remove [Your Name], [Date], ...
    text = re.sub(r"[ \t]+\n", "\n", text)       # trailing spaces
    text = re.sub(r"\n{3,}", "\n\n", text)       # collapse blank lines
    return text.strip()


def draft(state: State) -> State:
    #name = extract_name(state.get("sender", ""))
    name = state.get("name") or extract_name(state.get("sender", ""))
    greeting = (
        f"Address the customer by name as 'Dear {name},'."
        if name else
        "No personal name is available, so begin with 'Dear Sir/Madam,'."
    )
    user = (
        f"Category: {state.get('category')}\n"
        f"{greeting}\n"
        f"Customer email:\n{state.get('subject','')}\n{state.get('body','')}\n\n"
        f"Reference context (may be empty):\n{state.get('context') or '[none]'}\n\n"
        "Write the reply email body only."
    )
    try:
        state["draft"] = _clean_draft(ask(_DRAFT_SYSTEM, user))
    except Exception:
        logger.exception("Drafting failed; empty draft left for the officer")
        state["draft"] = ""
        state["error"] = "draft_failed"
    return state


# --- policy gate 
# def policy_gate(state: State) -> State:
#     risky = state.get("category") in HIGH_RISK_CATEGORIES or bool(state.get("error"))
#     state["requires_approval"] = risky
#     return state

def policy_gate(state: State) -> State:
    state["requires_approval"] = True   # everything goes to a human for now
    return state

def route(state: State) -> str:
    return "human_review" if state.get("requires_approval") else "auto_send"


# --- human review (PAUSES here via interrupt) -------------------------------
def human_review(state: State) -> State:
    decision = interrupt({
        "draft": state.get("draft"),
        "category": state.get("category"),
        "subject": state.get("subject"),
    })
    decision = decision or {}
    if decision.get("action") == "reject":
        state["status"] = "rejected"
    else:
        if decision.get("draft"):
            state["draft"] = decision["draft"]
        state["status"] = "approved"
    logger.info("Human decision: %s", state["status"])
    return state

def auto_send(state: State) -> State:
    state["status"] = "approved_auto"
    logger.info("Auto-approved (%s)", state.get("category"))
    return state


# --- build with the MongoDB checkpointer ------------------------------------
_client = MongoClient(settings.MONGO_URI)
_checkpointer = MongoDBSaver(_client)


def build_agent():
    g = StateGraph(State)
    g.add_node("classify", classify)
    g.add_node("gather_context", gather_context)
    g.add_node("draft", draft)
    g.add_node("policy_gate", policy_gate)
    g.add_node("human_review", human_review)
    g.add_node("auto_send", auto_send)

    g.add_edge(START, "classify")
    g.add_edge("classify", "gather_context")
    g.add_edge("gather_context", "draft")
    g.add_edge("draft", "policy_gate")
    g.add_conditional_edges(
        "policy_gate", route,
        {"human_review": "human_review", "auto_send": "auto_send"},
    )
    g.add_edge("human_review", END)
    g.add_edge("auto_send", END)
    return g.compile(checkpointer=_checkpointer)


agent = build_agent()


def _config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


def process_email(sender: str, name: str, subject: str, body: str, thread_id: str) -> dict:
    """Run an email through the agent. It pauses at human_review."""
    logger.info("Processing email from %s | %s", sender, subject[:60])
    config = _config(thread_id)
    result = agent.invoke(
        {"sender": sender, "name": name, "subject": subject, "body": body,
         "replied_at": datetime.now(WAT).strftime("%d %B %Y, %I:%M %p")}, config
    )
    paused = "__interrupt__" in result
    state = agent.get_state(config).values
    return {
        "category": state.get("category"),
        "draft": state.get("draft", ""),
        "requires_approval": paused,
        "status": "pending_review" if paused else state.get("status", "approved_auto"),
        "replied_at": state.get("replied_at"),
        "error": state.get("error"),
    }


def resume_email(thread_id: str, action: str, edited_draft: str | None = None) -> dict:
    """Resume a paused graph with the officer's decision (approve/reject)."""
    from langgraph.types import Command
    config = _config(thread_id)
    decision = {"action": action}
    if edited_draft:
        decision["draft"] = edited_draft
    result = agent.invoke(Command(resume=decision), config)
    return {"status": result.get("status"), "draft": result.get("draft", "")}
