from flask import Blueprint, request, jsonify, current_app   # current_app to access app config - global variables
from firebase_admin import auth
from firebase_admin.exceptions import FirebaseError
import os

auth_bp = Blueprint("auth", __name__)

def verify_firebase_token(req):
    auth_header = req.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None
    try:
        return auth.verify_id_token(auth_header[7:])
    except (FirebaseError, ValueError):
        return None


def _initial_role(email):
    trusted = {value.strip().lower() for value in os.getenv("STAFF_EMAILS", "").split(",") if value.strip()}
    return "admin" if email and email.lower() in trusted else "student"


@auth_bp.route("/register", methods=["POST"])
def register():
    decoded = verify_firebase_token(request)
    if not decoded:
        return jsonify({"error": "Unauthorized"}), 401

    db = current_app.config["db"]

    uid = decoded["uid"]
    email = decoded["email"]
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    if not name or len(name) > 120:
        return jsonify({"error": "A name of 1 to 120 characters is required"}), 400

    user_ref = db.collection("users").document(uid)
    if user_ref.get().exists:
        return jsonify({"message": "User already exists"})

    user_ref.set({
        "uid": uid,
        "email": email,
        "name": name,
        "role": _initial_role(email),
        "provider": decoded.get("firebase", {}).get("sign_in_provider", "unknown")
    })

    return jsonify({"message": "User registered"})


@auth_bp.route("/login", methods=["POST"])
def login():
    decoded = verify_firebase_token(request)
    if not decoded:
        return jsonify({"error": "Unauthorized"}), 401

    db = current_app.config["db"]
    uid = decoded["uid"]

    user_doc = db.collection("users").document(uid).get()
    if not user_doc.exists:
        return jsonify({"error": "User not found"}), 404
    data = user_doc.to_dict()
    if _initial_role(decoded.get("email")) == "admin" and data.get("role") != "admin":
        db.collection("users").document(uid).update({"role": "admin"})
        data["role"] = "admin"
    return jsonify(data)


@auth_bp.route("/google-login", methods=["POST"])
def google_login():
    decoded = verify_firebase_token(request)
    if not decoded:
        return jsonify({"error": "Unauthorized"}), 401

    db = current_app.config["db"]
    uid = decoded["uid"]
    email = decoded["email"]

    user_ref = db.collection("users").document(uid)
    user_doc = user_ref.get()

    if not user_doc.exists:
        return jsonify({
            "firstLogin": True,
            "email": email
        })

    return jsonify({
        "firstLogin": False,
        "role": user_doc.to_dict()["role"]
    })






@auth_bp.route("/set-role", methods=["POST"])
def set_role():
    decoded = verify_firebase_token(request)
    if not decoded:
        return jsonify({"error": "Unauthorized"}), 401

    db = current_app.config["db"]

    uid = decoded["uid"]
    email = decoded["email"]
    data = request.get_json(silent=True) or {}
    role = data.get("role")
    name = str(data.get("name", "")).strip()

    if role != "student":
        return jsonify({"error": "Self-service role assignment is limited to student accounts"}), 403
    if not name or len(name) > 120:
        return jsonify({"error": "A name of 1 to 120 characters is required"}), 400

    user_ref = db.collection("users").document(uid)

    existing = user_ref.get()
    if existing.exists and existing.to_dict().get("role") == "admin":
        role = "admin"
    user_ref.set({"uid": uid, "name": name, "email": email, "role": role,
                  "provider": decoded.get("firebase", {}).get("sign_in_provider", "unknown")}, merge=True)

    return jsonify({"message": "Role saved successfully"})
