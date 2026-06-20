import os
from pathlib import Path

from dotenv import load_dotenv

import chromadb
from chromadb.utils import embedding_functions
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

load_dotenv()

PDF_FOLDER = Path(__file__).parent / "pdfs"
CHROMA_PATH = str(Path(__file__).parent / "chroma_db")
COLLECTION = "cadastre_docs" 


def load_and_chunk():
    """Load PDFs, route by filename, and split with per-type chunk sizes."""
    law_docs, mail_docs, about_docs = [], [], []
    for file in PDF_FOLDER.glob("*.pdf"):
        try:
            pages = PyPDFLoader(str(file)).load()
            name = file.name.lower()
            if "law" in name:
                law_docs.extend(pages)
            elif "mail" in name:
                mail_docs.extend(pages)
            else:
                about_docs.extend(pages)
        except Exception as e:
            print(f"Failed to load {file.name}: {e}")

    print(f"Loaded {len(law_docs)} law, {len(mail_docs)} mail, {len(about_docs)} about pages.")

    big = RecursiveCharacterTextSplitter(chunk_size=1500, chunk_overlap=200)
    small = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=100)

    chunks = []
    chunks += big.split_documents(law_docs)
    chunks += small.split_documents(mail_docs)
    chunks += big.split_documents(about_docs)
    print(f"Produced {len(chunks)} chunks.")
    return chunks


def main():
    key = os.getenv("LLM_API_KEY")
    if not key:
        raise SystemExit("LLM_API_KEY is not set in .env")

    chunks = load_and_chunk()
    if not chunks:
        raise SystemExit("No chunks produced. Put PDFs in the pdfs/ folder.")

    client = chromadb.PersistentClient(path=CHROMA_PATH)
    embed_fn = embedding_functions.OpenAIEmbeddingFunction(
        api_key=key, model_name="text-embedding-3-small"
    )
    
    try:
        client.delete_collection(COLLECTION)
    except Exception:
        pass
    collection = client.create_collection(name=COLLECTION, embedding_function=embed_fn)

    # THIS is the step that was missing before: actually store the chunks.
    collection.add(
        ids=[f"chunk-{i}" for i in range(len(chunks))],
        documents=[c.page_content for c in chunks],
        metadatas=[c.metadata for c in chunks],
    )
    print(f"Indexed {len(chunks)} chunks into '{COLLECTION}' at {CHROMA_PATH}")


if __name__ == "__main__":
    main()