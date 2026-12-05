from typing import List
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

from app.rag.vectorstore import get_vectorstore


# =========================
# CONFIG
# =========================

CHUNK_SIZE = 800
CHUNK_OVERLAP = 100


# =========================
# HELPERS
# =========================

def _build_full_text(entry: dict) -> str:
    """
    Combine all text sources of an entry.
    """
    parts = [
        entry.get("title", ""),
        entry.get("content", ""),
        entry.get("attachments_text", "")
    ]
    return "\n\n".join(p for p in parts if p.strip())


def _chunk_text(text: str) -> List[Document]:
    """
    Split text into LangChain Document chunks.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP
    )

    docs = splitter.create_documents([text])
    return docs


# =========================
# PUBLIC API
# =========================

def ingest_entry(entry: dict):
    """
    Create or update embeddings for an entry.
    If entry already exists, old vectors are removed.
    """
    vectorstore = get_vectorstore()

    entry_id = entry["entry_id"]

    # 1️⃣ Remove existing vectors for this entry (edit-safe)
    vectorstore.delete(
        where={"entry_id": entry_id}
    )

    # 2️⃣ Build full text
    full_text = _build_full_text(entry)

    if not full_text.strip():
        raise ValueError("Entry text is empty")

    # 3️⃣ Chunk text
    chunks = _chunk_text(full_text)

    # 4️⃣ Attach metadata to each chunk
    documents = []
    for idx, chunk in enumerate(chunks):
        documents.append(
            Document(
                page_content=chunk.page_content,
                metadata={
                    "entry_id": entry_id,
                    "chunk_id": idx,
                    "title": entry.get("title", ""),
                    "category": entry.get("category") or "unknown",
                    "circular_number": entry.get("circular_number") or "",
                    "issued_at": entry.get("issued_at") or "",
                    "effective_from": entry.get("effective_from") or "",
                    "effective_to": entry.get("effective_to") or "",
                    "department": entry.get("department") or "",
                    "source_file_name": entry.get("source_file_name") or "",
                    "supersedes_entry_id": entry.get("supersedes_entry_id") or "",
                    "policy_key": entry.get("policy_key") or "",
                    "policy_value": entry.get("policy_value") or "",
                }
            )
        )

    # 5️⃣ Store embeddings
    vectorstore.add_documents(documents)

    # 6️⃣ Persist DB
    vectorstore.persist()


def delete_entry(entry_id: str):
    """
    Permanently remove an entry from vector store.
    """
    vectorstore = get_vectorstore()
    vectorstore.delete(where={"entry_id": entry_id})
    vectorstore.persist()
