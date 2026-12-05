from collections import defaultdict
from typing import Dict, List

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import PromptTemplate

from app.rag.vectorstore import get_vectorstore

# =========================
# CONFIG
# =========================

TOP_K_CHUNKS = 6          # total chunks retrieved
MAX_CHUNKS_PER_ENTRY = 2 # prevent context flooding

CHAT_MODEL = "gemini-2.5-flash"
TEMPERATURE = 0.3


# =========================
# PROMPT
# =========================

RAG_PROMPT = PromptTemplate(
    input_variables=["context", "question", "history"],
    template="""
You are a campus information assistant.

Rules:
- Answer ONLY using the provided context.
- Use conversation history ONLY to understand follow-up questions.
- If the question is unrelated to campus or the answer is not clearly available, say:
  "I don’t have enough information to answer that."
- Be concise and factual.
- Prefer dates, steps, and lists.
- Do NOT hallucinate.
- Do NOT add outside knowledge.

Conversation History:
{history}

Context:
{context}

Question:
{question}

Answer:
"""
)


# =========================
# CORE HELPERS
# =========================

def _group_chunks_by_entry(docs) -> Dict[str, List]:
    """
    Group retrieved chunks by entry_id.
    """
    grouped = defaultdict(list)

    for doc in docs:
        entry_id = doc.metadata.get("entry_id")
        if entry_id:
            grouped[entry_id].append(doc)

    return grouped


def _build_context(grouped_docs: Dict[str, List]) -> tuple[str, List[dict]]:
    """
    Build final context string and source list.
    Limits chunks per entry.
    """
    context_parts = []
    sources = []

    for entry_id, docs in grouped_docs.items():
        selected_docs = docs[:MAX_CHUNKS_PER_ENTRY]

        for doc in selected_docs:
            context_parts.append(doc.page_content)

        sources.append({
            "entry_id": entry_id,
            "title": selected_docs[0].metadata.get("title", "Untitled")
        })

    context_text = "\n\n".join(context_parts)
    return context_text, sources


# =========================
# MAIN RAG FUNCTION
# =========================

def query_rag(question: str, chat_history: list | None = None) -> dict:
    """
    Main RAG query function with limited conversation history.
    Returns:
    {
        "answer": str,
        "sources": [{ "entry_id": str, "title": str }]
    }
    """

    vectorstore = get_vectorstore()

    # -----------------------------
    # 1 Convert chat history to text
    # -----------------------------
    history_text = ""
    if chat_history:
        history_lines = []
        for msg in chat_history:
            role = "User" if msg.get("role") == "user" else "Assistant"
            content = msg.get("content", "")
            history_lines.append(f"{role}: {content}")
        history_text = "\n".join(history_lines)

    # -----------------------------
    # 2 Retrieve relevant chunks
    # -----------------------------
    docs = vectorstore.similarity_search(
        question,
        k=TOP_K_CHUNKS
    )

    if not docs:
        return {
            "answer": "I don’t have enough information to answer that.",
            "sources": []
        }

    # -----------------------------
    # 3 Group chunks by entry
    # -----------------------------
    grouped_docs = _group_chunks_by_entry(docs)

    # -----------------------------
    # 4 Build context
    # -----------------------------
    context_text, sources = _build_context(grouped_docs)

    # -----------------------------
    # 5 Ask Gemini
    # -----------------------------
    llm = ChatGoogleGenerativeAI(
        model=CHAT_MODEL,
        temperature=TEMPERATURE
    )

    final_prompt = RAG_PROMPT.invoke({
        "context": context_text,
        "question": question,
        "history": history_text
    })

    response = llm.invoke(final_prompt)

    # -----------------------------
    # 6 Return structured result
    # -----------------------------
    return {
        "answer": response.content.strip(),
        "sources": sources
    }
