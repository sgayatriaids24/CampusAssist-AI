"""Evidence checks shared by the enquiry and reviewer agents."""
from datetime import date
import re

TOPICS = ("attendance", "examinations", "fees", "library")


def classify_topic(question: str) -> str:
    text = question.lower()
    patterns = {
        "attendance": r"attend|absent|leave|shortage|percentage",
        "examinations": r"exam|examination|hall.?ticket|internal|semester|result|retest",
        "fees": r"fee|tuition|payment|scholarship|fine|refund",
        "library": r"librar|book|borrow|issue|return|overdue",
    }
    for topic, pattern in patterns.items():
        if re.search(pattern, text):
            return topic
    return "other"


def _date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def detect_conflicts(evidence, today=None):
    """Conservative conflict check; newer issue dates alone never supersede."""
    today = today or date.today()
    reasons, conflict_reasons, sources = [], [], set()
    active = []
    for item in evidence:
        meta = item.get("metadata", item)
        if item.get("entry_id"):
            sources.add(item["entry_id"])
        start, end = _date(meta.get("effective_from")), _date(meta.get("effective_to"))
        if not meta.get("issued_at") and not start and not end:
            reasons.append("Circular issue and effective dates are unknown, so current validity cannot be confirmed.")
        if start and start > today:
            reasons.append("A retrieved circular is not yet in effect.")
            continue
        if end and end < today:
            reasons.append("A retrieved circular has expired or its current validity is unclear.")
            continue
        active.append((meta, item))
    # An explicit supersedes link is the only accepted precedence rule.
    superseded = {str(meta.get("supersedes_entry_id")) for meta, _ in active if meta.get("supersedes_entry_id")}
    active = [(meta, item) for meta, item in active if str(item.get("entry_id", "")) not in superseded]
    # Compare explicit policy values/instructions recorded by staff. Do not infer conflict from prose similarity.
    by_key = {}
    text_rules = {}
    for meta, item in active:
        key, value = meta.get("policy_key"), meta.get("policy_value")
        if key and value is not None:
            by_key.setdefault(str(key).lower(), []).append((str(value).strip().lower(), item.get("entry_id")))
        # Conservative fallback for legacy entries without structured policy fields.
        text = item.get("text", "")
        checks = (("attendance threshold", r"attendance.{0,35}?\b(\d+(?:\.\d+)?\s*(?:%|percent))|\b(\d+(?:\.\d+)?\s*(?:%|percent)).{0,20}attendance"),
                  ("fee amount", r"(?:fee|fine|tuition).{0,35}?\b(₹\s*\d+(?:,\d{3})*(?:\.\d+)?|\d+(?:,\d{3})*(?:\.\d+)?\s*(?:rupees|INR))"),
                  ("library loan period", r"(?:return|borrow|loan).{0,35}?\b(\d+\s*days?)|\b(\d+\s*days?).{0,20}(?:return|borrow|loan)"))
        for rule_key, pattern in checks:
            values = re.findall(pattern, text, flags=re.IGNORECASE | re.DOTALL)
            for rule_value in values:
                if isinstance(rule_value, tuple):
                    rule_value = next((part for part in rule_value if part), "")
                if rule_value:
                    text_rules.setdefault(rule_key, {}).setdefault(item.get("entry_id"), set()).add(re.sub(r"\s+", "", rule_value.lower()))
    for key, values in by_key.items():
        distinct = {value for value, _ in values}
        if len(distinct) > 1:
            reason = f"Retrieved circulars give incompatible values for {key}."
            reasons.append(reason)
            conflict_reasons.append(reason)
            sources.update(entry_id for _, entry_id in values if entry_id)
    for key, per_entry in text_rules.items():
        ids = list(per_entry)
        for index, first in enumerate(ids):
            for second in ids[index + 1:]:
                if per_entry[first].isdisjoint(per_entry[second]):
                    reason = f"Retrieved circulars give incompatible values for {key}."
                    reasons.append(reason)
                    conflict_reasons.append(reason)
                    sources.update(entry_id for entry_id in (first, second) if entry_id)
    return {"conflict": bool(conflict_reasons), "requires_review": bool(reasons), "reasons": list(dict.fromkeys(reasons)), "source_ids": sorted(sources)}


def review_response(question, draft, evidence, specialist_result):
    if not evidence or specialist_result.get("insufficient_evidence"):
        return {"decision": "needs_staff_review", "reasons": ["There is not enough current college document evidence to verify an answer."], "source_ids": [e.get("entry_id") for e in evidence if e.get("entry_id")]}
    conflict = detect_conflicts(evidence)
    if conflict["conflict"]:
        return {"decision": "conflict_detected", "reasons": conflict["reasons"], "source_ids": conflict["source_ids"]}
    if conflict["requires_review"]:
        return {"decision": "needs_staff_review", "reasons": conflict["reasons"], "source_ids": conflict["source_ids"]}
    cited = set(specialist_result.get("source_ids", []))
    available = {e.get("entry_id") for e in evidence}
    if not draft.strip() or not cited or not cited.issubset(available):
        return {"decision": "needs_staff_review", "reasons": ["The proposed answer could not be verified against its cited evidence."], "source_ids": sorted(cited & available)}
    return {"decision": "approved", "reasons": [], "source_ids": sorted(cited)}
