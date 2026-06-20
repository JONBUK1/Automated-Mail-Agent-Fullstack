from dotenv import load_dotenv
load_dotenv()
import os
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

from config import logger


ALLOWED_DOMAINS = set(
    d.strip() for d in os.getenv("ALLOWED_DOMAINS", "").split(",") if d.strip()
)


def _allowed(url: str) -> bool:
    return urlparse(url).netloc.lower() in ALLOWED_DOMAINS


def fetch_official(url: str) -> str:
    """Fetch one official page as text ('' if blocked or on any error)."""
    if not _allowed(url):
        logger.warning("Blocked: non-official URL: %s", url)
        return ""
    try:
        response = requests.get(url, timeout=15, headers={"User-Agent": "NigerianMiningCadastreAgent/1.0"})
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer"]):  #find all tags to remove
            tag.decompose()  # Remove unwanted tags
        text = " ".join(soup.get_text(separator=" ").split())
        logger.info("Fetched official page (%d chars)", len(text))
        return text[:5000]
    except Exception as e:
        logger.error("official fetch failed: %s", e)
        return ""
