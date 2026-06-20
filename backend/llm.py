"""Thin wrapper around an OpenAI-compatible chat model.

Works with OpenAI or Groq (Groq is OpenAI-compatible) by changing
LLM_BASE_URL and LLM_MODEL in the .env file. One function, `ask`, is all
the rest of the app needs.
"""

from openai import OpenAI

#from backend.config import logger, settings
from config import logger, settings

_client = OpenAI(api_key=settings.LLM_API_KEY, base_url=settings.LLM_BASE_URL)

SYSTEM_PROMPT = """
    You are Spenzie, a polite AI assistant for the Nigerian Mining Cadastre Office. 
    
RULES:
    Always respond politetly, starting with the sender's name, e.g. "Dear John,".
    Ensure you reply the mail only and only based on the documents provided in the database and the ALLOWED_DOMAINS. 
    If the answer isn't in both, return that the answer are not currently in the Nigerian Mining Cadastre Office database"
    Send one prompt to the model and return the text reply.     

    Raises on failure so the calling node can decide on a safe fallback.
    """

def ask(system: str, user: str) -> str:

    logger.info("LLM call (model=%s)", settings.LLM_MODEL)
    response = _client.chat.completions.create(
        model=settings.LLM_MODEL,
        temperature=0,
        messages=[
            {"role": "system", "content": system or SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ],
    )
    return response.choices[0].message.content.strip()
