"""Enquiry Agent orchestration and persistent staff review queue."""
import hmac
import os
import uuid
import json
import re
from urllib.request import Request, urlopen
from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, request

from app.auth.firebase_auth import require_firebase_auth
from app.workflow.a2a_agent import call_policy_specialist
from app.workflow.policy import classify_topic, review_response
from app.workflow.reviewer import review_draft

enquiry_bp = Blueprint("enquiries", __name__)


def _retrieve(question):
    from app.rag.vectorstore import get_vectorstore
    docs = get_vectorstore().similarity_search(question, k=8)
    evidence, counts = [], {}
    for doc in docs:
        meta = dict(doc.metadata or {})
        entry_id = meta.get("entry_id")
        if not entry_id or counts.get(entry_id, 0) >= 2:
            continue
        counts[entry_id] = counts.get(entry_id, 0) + 1
        evidence.append({
            "entry_id": str(entry_id), "text": doc.page_content,
            "metadata": {key: meta.get(key) for key in ("title", "category", "circular_number", "issued_at", "effective_from", "effective_to", "department", "source_file_name", "supersedes_entry_id", "policy_key", "policy_value")},
        })
    return evidence


def _now():
    return datetime.now(timezone.utc).isoformat()


def _notify_n8n_decision(enquiry_id, event):
    target = os.getenv("N8N_DECISION_WEBHOOK_URL")
    if not target:
        return
    headers = {"Content-Type": "application/json"}
    secret = os.getenv("N8N_DECISION_WEBHOOK_SECRET")
    if secret:
        headers["X-CampusAssist-Webhook-Key"] = secret
    try:
        req = Request(target, data=json.dumps({"enquiry_id": enquiry_id, **event}).encode(), headers=headers, method="POST")
        with urlopen(req, timeout=8) as response:
            response.read(256)
    except Exception as exc:
        current_app.logger.warning("Could not forward staff decision to n8n for %s (%s)", enquiry_id, type(exc).__name__)


def process_enquiry(question, enquiry_id=None, actor=None, channel="web"):
    question = question.strip() if isinstance(question, str) else ""
    if not 4 <= len(question) <= 2000:
        raise ValueError("Question must contain 4 to 2000 characters")
    enquiry_id = enquiry_id or str(uuid.uuid4())
    if not isinstance(enquiry_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", enquiry_id):
        raise ValueError("enquiry_id may contain only letters, numbers, underscores, and hyphens")
    ref = current_app.config["db"].collection("enquiries").document(enquiry_id)
    existing = ref.get()
    if existing.exists:
        record = existing.to_dict()
        if record.get("question") == question:
            return record
        raise ValueError("enquiry_id is already used for a different question")
    topic = classify_topic(question)
    evidence = _retrieve(question)
    specialist = {"answer": "", "source_ids": [], "insufficient_evidence": True}
    error = None
    try:
        specialist = call_policy_specialist(question, evidence, enquiry_id)
    except Exception as exc:
        current_app.logger.warning("A2A policy specialist unavailable for enquiry %s (%s)", enquiry_id, type(exc).__name__)
        error = "Policy Specialist is temporarily unavailable."
    review = review_response(question, specialist.get("answer", ""), evidence, specialist)
    if review.get("decision") == "approved":
        review = review_draft(question, specialist.get("answer", ""), evidence, specialist.get("source_ids", []))
    if topic == "other":
        review = {"decision": "needs_staff_review", "reasons": ["This question is outside attendance, examinations, fees, and library policy."], "source_ids": review["source_ids"]}
    if error:
        review = {"decision": "needs_staff_review", "reasons": [error], "source_ids": review["source_ids"]}
    final = review["decision"] == "approved"
    status = "approved" if final else "pending_staff_review"
    sources = []
    ids = set(review.get("source_ids", []))
    for item in evidence:
        if item["entry_id"] in ids:
            sources.append({"entry_id": item["entry_id"], **item["metadata"]})
    record = {
        "enquiry_id": enquiry_id, "question": question, "topic": topic, "channel": channel,
        "status": status, "outcome": review["decision"], "draft_answer": specialist.get("answer", ""),
        "answer": specialist.get("answer", "") if final else "Your question has been sent to college staff for review. We’ll provide a verified response when it’s available.",
        "evidence": evidence, "sources": sources, "source_ids": review.get("source_ids", []),
        "review_reasons": review.get("reasons", []), "created_at": _now(), "updated_at": _now(),
        "submitted_by": (actor or {}).get("uid"), "decision_history": [],
    }
    ref.set(record)
    return record


def _n8n_authorized():
    expected = os.getenv("N8N_BACKEND_API_KEY", "")
    supplied = request.headers.get("X-Backend-API-Key", "")
    return bool(expected) and hmac.compare_digest(expected, supplied)


@enquiry_bp.post("/api/enquiries")
@require_firebase_auth()
def create_enquiry():
    data = request.get_json(silent=True) or {}
    try:
        result = process_enquiry(data.get("question"), data.get("enquiry_id"), request.user, "web")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(result), 200


@enquiry_bp.post("/api/internal/enquiries")
def n8n_create_enquiry():
    if not _n8n_authorized():
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json(silent=True) or {}
    try:
        result = process_enquiry(data.get("question"), data.get("enquiry_id"), {"uid": "n8n"}, "n8n")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(result), 200


@enquiry_bp.get("/api/staff/enquiries/pending")
@require_firebase_auth(required_role="admin")
def pending_enquiries():
    docs = current_app.config["db"].collection("enquiries").where("status", "==", "pending_staff_review").stream()
    results = [doc.to_dict() for doc in docs]
    results.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return jsonify(results), 200


@enquiry_bp.post("/api/staff/enquiries/<enquiry_id>/decision")
@require_firebase_auth(required_role="admin")
def decide_enquiry(enquiry_id):
    data = request.get_json(silent=True) or {}
    decision = data.get("decision")
    response = (data.get("response") or "").strip()
    if decision not in ("approve", "edit", "reject"):
        return jsonify({"error": "Decision must be approve, edit, or reject"}), 400
    if decision in ("approve", "edit") and not response:
        return jsonify({"error": "A final response is required for approval"}), 400
    if len(response) > 5000 or len(str(data.get("comments", ""))) > 2000:
        return jsonify({"error": "Response or comments exceed the allowed length"}), 400
    ref = current_app.config["db"].collection("enquiries").document(enquiry_id)
    snapshot = ref.get()
    if not snapshot.exists:
        return jsonify({"error": "Enquiry not found"}), 404
    record = snapshot.to_dict()
    if record.get("status") != "pending_staff_review":
        return jsonify({"error": "Enquiry is no longer pending review"}), 409
    status = "rejected" if decision == "reject" else "approved"
    event = {"decision": decision, "staff_uid": request.user["uid"], "staff_email": request.user.get("email"), "comments": str(data.get("comments", ""))[:2000], "response": response, "decided_at": _now()}
    history = list(record.get("decision_history", [])) + [event]
    ref.update({"status": status, "outcome": status, "answer": response if status == "approved" else "This enquiry was reviewed by college staff and declined. Please contact the relevant office for assistance.", "decision_history": history, "updated_at": _now()})
    _notify_n8n_decision(enquiry_id, event)
    return jsonify({"enquiry_id": enquiry_id, "status": status, "answer": response if status == "approved" else "This enquiry was reviewed by college staff and declined."}), 200


@enquiry_bp.post("/api/chat")
@require_firebase_auth()
def legacy_chat():
    data = request.get_json(silent=True) or {}
    try:
        result = process_enquiry(data.get("question"), actor=request.user, channel="web")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(result), 200
