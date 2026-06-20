"""RAG document search. Only searches; create_index.py builds the index."""

import os
from pathlib import Path

from dotenv import load_dotenv
import chromadb
from chromadb.utils import embedding_functions

from config import logger

load_dotenv()

CHROMA_PATH = str(Path(__file__).parent / "chroma_db")
COLLECTION = "cadastre_docs"

_collection = None
try:
    _client = chromadb.PersistentClient(path=CHROMA_PATH)
    _collection = _client.get_collection(
        name=COLLECTION,
        embedding_function=embedding_functions.OpenAIEmbeddingFunction(
            api_key=os.getenv("LLM_API_KEY"),
            model_name="text-embedding-3-small",
        ),
    )
    logger.info("RAG index loaded: %s", COLLECTION)
except Exception as e:
    logger.warning("RAG index not available (%s). search() will return empty.", e)


def search(query: str, k: int = 3) -> str:
    """Return top-k matching chunks as one string ('' if none/unavailable)."""
    if _collection is None:
        return ""
    logger.info("RAG search: %s", query[:60])  #show q uest characters, not full query
    try:
        results = _collection.query(query_texts=[query], n_results=k)
        docs = results.get("documents", [[]])[0] #fall back to empty list if no docs
        return "\n\n".join(docs)
    except Exception as e:
        logger.error("Search error: %s", e)
        return ""
