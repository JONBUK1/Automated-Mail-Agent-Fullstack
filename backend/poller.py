"""Gmail intake poller (simple).

Checks the inbox every POLL_INTERVAL seconds, sends each new email to the
agent (POST /emails/process), and marks it read. Uses Google client id/secret
from .env (no credentials.json needed).
"""
from dotenv import load_dotenv
load_dotenv()
import base64
import os
import time

import requests
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from datetime import datetime, timedelta, timezone

from config import logger


WAT = timezone(timedelta(hours=1))
SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
POLL_INTERVAL = int(os.getenv("POLL_INTERVAL", "60"))


def get_service():
    """Log in once (reuse token.json after) and return a Gmail client."""
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            client_config = {
                "installed": {
                    "client_id": os.getenv("GOOGLE_CLIENT_ID"),
                    "client_secret": os.getenv("GOOGLE_CLIENT_SECRET"),
                    "auth_uri": os.getenv("AUTH_URI"),
                    "token_uri": os.getenv("TOKEN_URI"),
                    "redirect_uris": ["http://localhost:8080/"],
                }
            }
            flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
            creds = flow.run_local_server(port=8080)
        with open("token.json", "w") as f:
            f.write(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def _header(headers, name):
    for h in headers:
        if h["name"].lower() == name.lower():
            return h["value"]
    return ""


def _body(payload):
    if payload.get("mimeType") == "text/plain" and payload.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", "ignore")
    for part in payload.get("parts", []):
        text = _body(part)
        if text:
            return text
    return ""


def handle_message(service, msg_id):
    msg = service.users().messages().get(userId="me", id=msg_id, format="full").execute()
    headers = msg["payload"].get("headers", [])
    email = {
        "sender": _header(headers, "From"),
        "subject": _header(headers, "Subject"),
        "body": _body(msg["payload"]) or msg.get("snippet", ""),
        "sent_at": _header(headers, "Date"),
    }
    requests.post(f"{BACKEND_URL}/emails/process", json=email, timeout=60).raise_for_status()
    logger.info("Processed email from %s", email["sender"])
    service.users().messages().modify(
        userId="me", id=msg_id, body={"removeLabelIds": ["UNREAD"]}
    ).execute()


def poll_once(service):
    result = service.users().messages().list(userId="me", q="is:unread", maxResults=10).execute()
    for m in result.get("messages", []):
        try:
            handle_message(service, m["id"])
        except Exception:
            logger.exception("Failed on message %s; will retry next poll", m["id"])


def main():
    service = get_service()
    logger.info("Gmail poller started (every %ds)", POLL_INTERVAL)
    while True:
        try:
            poll_once(service)
        except Exception:
            logger.exception("Poll cycle failed; continuing")
        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
