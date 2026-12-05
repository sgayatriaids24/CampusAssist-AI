from functools import wraps
from flask import request, jsonify, current_app
from firebase_admin import auth
from firebase_admin.exceptions import FirebaseError
import os


def require_firebase_auth(required_role=None):
    """
    Decorator to:
    1. Verify Firebase ID token
    2. Fetch user from Firestore
    3. Optionally check role
    """

    def decorator(route_function):
        @wraps(route_function)
        def wrapper(*args, **kwargs):
            # -----------------------------
            # 1. Get Authorization header
            # -----------------------------
            auth_header = request.headers.get("Authorization")

            if not auth_header or not auth_header.startswith("Bearer "):
                return jsonify({"error": "Missing Authorization header"}), 401

            token = auth_header.split("Bearer ")[1]

            # -----------------------------
            # 2. Verify Firebase token
            # -----------------------------
            try:
                decoded_token = auth.verify_id_token(token)
            except (FirebaseError, ValueError):
                return jsonify({"error": "Invalid or expired token"}), 401

            uid = decoded_token.get("uid")
            if not uid:
                return jsonify({"error": "Invalid token payload"}), 401

            # -----------------------------
            # 3. Fetch user from Firestore
            # -----------------------------
            db = current_app.config["db"]
            user_doc = db.collection("users").document(uid).get()

            if not user_doc.exists:
                return jsonify({"error": "User not registered"}), 403

            user_data = user_doc.to_dict()

            # -----------------------------
            # 4. Role check (if required)
            # -----------------------------
            if required_role:
                user_role = user_data.get("role")

                if user_role != required_role:
                    return jsonify({"error": "Forbidden"}), 403
                if required_role == "admin":
                    allowlist = {value.strip().lower() for value in os.getenv("STAFF_EMAILS", "").split(",") if value.strip()}
                    email = (decoded_token.get("email") or "").lower()
                    if not allowlist or email not in allowlist:
                        return jsonify({"error": "Staff access is not provisioned for this account"}), 403

            # -----------------------------
            # 5. Attach user to request
            # -----------------------------
            request.user = {
                "uid": uid,
                "email": decoded_token.get("email"),
                "role": user_data.get("role")
            }

            # -----------------------------
            # 6. Call the original route
            # -----------------------------
            return route_function(*args, **kwargs)

        return wrapper

    return decorator
