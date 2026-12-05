import os
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_community.vectorstores import Chroma

from dotenv import load_dotenv
load_dotenv()

# =========================
# CONFIG
# =========================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CHROMA_DB_DIR = os.path.join(BASE_DIR, "../../chroma_db")

EMBEDDING_MODEL = "models/gemini-embedding-001"

# =========================
# SINGLETONS
# =========================

_vectorstore = None
_embeddings = None


def get_embeddings():
    """
    Initialize Gemini embeddings once and reuse.
    """
    global _embeddings

    if _embeddings is None:
        _embeddings = GoogleGenerativeAIEmbeddings(
            model=EMBEDDING_MODEL
        )

    return _embeddings


def get_vectorstore():
    """
    Initialize persistent ChromaDB once and reuse.
    """
    global _vectorstore

    if _vectorstore is None:
        os.makedirs(CHROMA_DB_DIR, exist_ok=True)

        _vectorstore = Chroma(
            persist_directory=CHROMA_DB_DIR,
            embedding_function=get_embeddings()
        )

    return _vectorstore

