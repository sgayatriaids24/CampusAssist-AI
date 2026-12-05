import uuid
from flask import Blueprint, request, jsonify
from firebase_admin import firestore, storage
from werkzeug.utils import secure_filename
from pypdf import PdfReader
import io
from flask import current_app

from app.rag.ingest import ingest_entry, delete_entry

from app.auth.firebase_auth import require_firebase_auth


entries_bp = Blueprint("entries", __name__)
# db = firestore.client()
# bucket = storage.bucket()


def get_db():                           # using lazy loading to avoid circular imports in Flask app
    return firestore.client()

def get_bucket():
    return storage.bucket()


# =========================
# HELPERS
# =========================

def extract_pdf_text(file_stream) -> str:
    """
    Extract text from a PDF file stream.
    """
    reader = PdfReader(file_stream)
    text = []

    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text.append(page_text)

    return "\n".join(text)



# =========================
# GET ENTRIES (ALL USERS)  
# =========================


@entries_bp.route("/api/entries", methods=["GET"])
@require_firebase_auth(required_role="admin")
def list_entries():
    db = current_app.config["db"]

    docs = (
        db.collection("entries")
        .order_by("created_at", direction=firestore.Query.DESCENDING)
        .stream()
    )

    entries = [doc.to_dict() for doc in docs]
    return jsonify(entries), 200



# =========================
# CREATE ENTRY (ADMIN)
# =========================

@entries_bp.route("/api/entries", methods=["POST"])
@require_firebase_auth(required_role="admin")
def create_entry():
    """
    Create a new knowledge entry:
    - Save metadata to Firestore
    - Upload PDFs to Storage
    - Generate embeddings
    """
    db = get_db() 
    bucket = get_bucket()

    title = request.form.get("title")
    content = request.form.get("content")

    if not title or not content:
        return jsonify({"error": "Title and content are required"}), 400

    entry_id = str(uuid.uuid4())
    metadata = {
        key: request.form.get(key, "").strip()
        for key in ("category", "circular_number", "issued_at", "effective_from", "effective_to", "department", "supersedes_entry_id", "policy_key", "policy_value")
    }
    if metadata["category"] not in ("", "attendance", "examinations", "fees", "library", "other"):
        return jsonify({"error": "Invalid category"}), 400

    attachments_text = []
    attachment_refs = []

    # -------------------------
    # Handle file uploads
    # -------------------------
    files = request.files.getlist("attachments")
    source_file_name = ""

    for file in files:
        if file.filename.endswith(".pdf"):
            filename = secure_filename(file.filename)
            source_file_name = filename
            storage_path = f"entries/{entry_id}/{filename}"

            # Upload to Firebase Storage
            blob = bucket.blob(storage_path)
            blob.upload_from_file(file, content_type="application/pdf")

            # Reset stream pointer for reading
            file.stream.seek(0)

            # Extract text
            pdf_text = extract_pdf_text(file.stream)
            attachments_text.append(pdf_text)

            attachment_refs.append({
                "file_name": filename,
                "storage_path": storage_path
            })

    # -------------------------
    # Store entry in Firestore
    # -------------------------
    entry_data = {
        "entry_id": entry_id,
        "title": title,
        "content": content,
        "attachment_refs": attachment_refs,
        "created_at": firestore.SERVER_TIMESTAMP,
        "source_file_name": source_file_name,
        **metadata,
    }
    db.collection("entries").document(entry_id).set(entry_data)

    # -------------------------
    # Ingest into vector DB
    # -------------------------
    ingest_entry({
        "entry_id": entry_id,
        "title": title,
        "content": content,
        "attachments_text": "\n".join(attachments_text),
        "source_file_name": source_file_name,
        **metadata,
    })

    return jsonify({
        "message": "Entry created successfully",
        "entry_id": entry_id
    }), 201


# =========================
# DELETE ENTRY (ADMIN)
# =========================

@entries_bp.route("/api/entries/<entry_id>", methods=["DELETE"])
@require_firebase_auth(required_role="admin")
def remove_entry(entry_id):
    """
    Permanently delete entry:
    - Firestore
    - Storage files
    - Vector DB
    """
    db = get_db()
    bucket = get_bucket()
    
    # Delete Firestore doc
    doc_ref = db.collection("entries").document(entry_id)
    doc = doc_ref.get()

    if not doc.exists:
        return jsonify({"error": "Entry not found"}), 404

    entry_data = doc.to_dict()

    # Delete storage files
    for ref in entry_data.get("attachment_refs", []):
        blob = bucket.blob(ref["storage_path"])
        blob.delete()

    # Delete Firestore document
    doc_ref.delete()

    # Delete embeddings
    delete_entry(entry_id)

    return jsonify({"message": "Entry deleted successfully"}), 200


# update entry ? 

@entries_bp.route("/api/entries/<entry_id>", methods=["PUT"])
@require_firebase_auth(required_role="admin")
def update_entry(entry_id):
    db = get_db()
    bucket = get_bucket()

    doc_ref = db.collection("entries").document(entry_id)
    doc = doc_ref.get()

    if not doc.exists:
        return jsonify({"error": "Entry not found"}), 404

    title = request.form.get("title")
    content = request.form.get("content")

    if not title or not content:
        return jsonify({"error": "Title and content are required"}), 400

    metadata = {key: request.form.get(key, doc.to_dict().get(key, "")).strip() for key in ("category", "circular_number", "issued_at", "effective_from", "effective_to", "department", "supersedes_entry_id", "policy_key", "policy_value")}
    if metadata["category"] not in ("", "attendance", "examinations", "fees", "library", "other"):
        return jsonify({"error": "Invalid category"}), 400
    attachments_text = []
    attachment_refs = doc.to_dict().get("attachment_refs", [])

    files = request.files.getlist("attachments")
    source_file_name = doc.to_dict().get("source_file_name", "")

    if files:
        # Delete old files
        for ref in attachment_refs:
            bucket.blob(ref["storage_path"]).delete()

        attachment_refs = []

        for file in files:
            if file.filename.endswith(".pdf"):
                filename = secure_filename(file.filename)
                source_file_name = filename
                storage_path = f"entries/{entry_id}/{filename}"

                blob = bucket.blob(storage_path)
                blob.upload_from_file(file, content_type="application/pdf")

                file.stream.seek(0)
                pdf_text = extract_pdf_text(file.stream)
                attachments_text.append(pdf_text)

                attachment_refs.append({
                    "file_name": filename,
                    "storage_path": storage_path
                })
    else:
        # Preserve PDF evidence when only text or metadata changes.
        for ref in attachment_refs:
            try:
                pdf_bytes = bucket.blob(ref["storage_path"]).download_as_bytes()
                attachments_text.append(extract_pdf_text(io.BytesIO(pdf_bytes)))
            except Exception:
                current_app.logger.warning("Could not re-read attachment for entry %s", entry_id)

    # Update Firestore
    doc_ref.update({
        "title": title,
        "content": content,
        "attachment_refs": attachment_refs,
        "source_file_name": source_file_name,
        **metadata,
    })

    # Re-ingest (old vectors auto-deleted)
    ingest_entry({
        "entry_id": entry_id,
        "title": title,
        "content": content,
        "attachments_text": "\n".join(attachments_text),
        "source_file_name": source_file_name,
        **metadata,
    })

    return jsonify({"message": "Entry updated successfully"}), 200




