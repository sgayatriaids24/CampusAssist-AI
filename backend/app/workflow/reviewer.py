"""Independent Response Reviewer Agent backed by a separate grounded check."""
import json
import os

from app.workflow.policy import detect_conflicts


def review_draft(question, draft, evidence, cited_source_ids):
    conflict = detect_conflicts(evidence)
    if conflict["conflict"]:
        return {"decision": "conflict_detected", "reasons": conflict["reasons"], "source_ids": conflict["source_ids"]}
    if conflict["requires_review"]:
        return {"decision": "needs_staff_review", "reasons": conflict["reasons"], "source_ids": conflict["source_ids"]}
    available = {item.get("entry_id") for item in evidence}
    cited = set(cited_source_ids or [])
    if not evidence or not draft.strip() or not cited or not cited.issubset(available):
        return {"decision": "needs_staff_review", "reasons": ["Evidence or valid citations are missing."], "source_ids": sorted(cited & available)}
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI
        from langchain_core.messages import HumanMessage, SystemMessage
        llm = ChatGoogleGenerativeAI(model=os.getenv("GEMINI_CHAT_MODEL", "gemini-2.5-flash"), temperature=0)
        payload = {"question": question, "draft_answer": draft,
                   "cited_source_ids": list(cited),
                   "evidence": [{"entry_id": item["entry_id"], "metadata": item.get("metadata", {}), "text": item.get("text", "")} for item in evidence]}
        result = llm.invoke([
            SystemMessage(content=("You are an independent Response Reviewer. Check each material factual claim in the draft against only the supplied evidence. "
                "Check source identity and any circular effective dates. Do not assume a newer issue date supersedes another. "
                "If any claim is unsupported, unclear, exceptional, or inadequately sourced, request staff review. "
                "Return only JSON: {decision: approved|needs_staff_review, reasons: string[], source_ids: string[]}. "
                "Never approve an answer that relies on an unlisted or contradictory source.")),
            HumanMessage(content=json.dumps(payload, ensure_ascii=False)),
        ]).content
        if isinstance(result, list):
            result = "".join(part.get("text", "") for part in result if isinstance(part, dict))
        parsed = json.loads(str(result).strip().removeprefix("```json").removesuffix("```").strip())
        reviewed_ids = set(parsed.get("source_ids", []))
        if parsed.get("decision") != "approved" or not reviewed_ids or not reviewed_ids.issubset(available) or not reviewed_ids.issubset(cited):
            return {"decision": "needs_staff_review", "reasons": parsed.get("reasons") or ["The draft could not be independently verified."], "source_ids": sorted(set(parsed.get("source_ids", [])) & available)}
        return {"decision": "approved", "reasons": [], "source_ids": sorted(reviewed_ids)}
    except Exception:
        return {"decision": "needs_staff_review", "reasons": ["The independent response review could not be completed."], "source_ids": sorted(cited)}
