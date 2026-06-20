"""Storage layer.

MongoDB holds the email records (with their category and draft).
S3 holds attachments (CVs, maps, coordinate files) — only the S3 link is
stored in Mongo, never the file itself. S3 is optional: if no bucket is
configured, attachment upload is skipped gracefully.
"""

import uuid
from datetime import datetime, timezone

from pymongo import MongoClient

from config import logger, settings

# --- MongoDB ---
_client = MongoClient(settings.MONGO_URI)
_db = _client[settings.MONGO_DB]
_emails = _db["emails"]
_emails.create_index("category")  # fast "list by category" queries


def save_email(record: dict) -> dict:
    """Insert a processed email record and return it (with its id)."""
    record["_id"] = uuid.uuid4().hex
    record["created_at"] = datetime.now(timezone.utc).isoformat()
    record.setdefault("folder", "inbox")   # new mail lands in Inbox
    record.setdefault("starred", False)
    _emails.insert_one(record)
    logger.info("Saved email %s (category=%s)", record["_id"], record.get("category"))
    return record


def list_emails(category: str | None = None) -> list[dict]:
    """Return all emails, optionally filtered by category, newest first."""
    query = {"category": category} if category else {}
    return list(_emails.find(query).sort("created_at", -1))


def get_email(email_id: str) -> dict | None:
    return _emails.find_one({"_id": email_id})


def update_email(email_id: str, changes: dict) -> dict | None:
    _emails.update_one({"_id": email_id}, {"$set": changes})
    logger.info("Updated email %s: %s", email_id, list(changes.keys()))
    return get_email(email_id)


def category_counts() -> dict:
    """Return {category: count} for the dashboard sidebar."""
    pipeline = [{"$group": {"_id": "$category", "n": {"$sum": 1}}}]
    return {row["_id"]: row["n"] for row in _emails.aggregate(pipeline)}


# --- S3 (optional) ---
def upload_attachment(file_bytes: bytes, filename: str) -> str:
    """Upload an attachment to S3 and return a reference, or '' if no bucket.

    Kept simple and optional so the app runs without AWS configured.
    """
    if not settings.S3_BUCKET:
        logger.info("No S3 bucket configured; skipping upload of %s", filename)
        return ""
    try:
        import boto3

        key = f"attachments/{uuid.uuid4().hex}_{filename}"
        boto3.client("s3", region_name=settings.AWS_REGION).put_object(
            Bucket=settings.S3_BUCKET, Key=key, Body=file_bytes
        )
        ref = f"s3://{settings.S3_BUCKET}/{key}"
        logger.info("Uploaded attachment to %s", ref)
        return ref
    except Exception:
        logger.exception("S3 upload failed for %s", filename)
        return ""
