# backend/app/main.py

import os
import json
from dotenv import load_dotenv

load_dotenv()

from flask import Flask
from flask_cors import CORS

import firebase_admin
from firebase_admin import credentials, firestore, storage

from app.auth.routes import auth_bp
from app.api.entries import entries_bp
from app.workflow.a2a_agent import a2a_bp
from app.workflow.enquiries import enquiry_bp



def init_firebase():
    """
    Initialize Firebase Admin SDK exactly once.
    Safe for Gunicorn, Docker, Cloud Run, any cloud.
    """
    if firebase_admin._apps:
        return

    firebase_options = {
        "storageBucket": os.getenv("FIREBASE_STORAGE_BUCKET", "campusassist-ai-2026.firebasestorage.app"),
        "projectId": os.getenv("GOOGLE_CLOUD_PROJECT", "campusassist-ai-2026"),
    }

    # 1️ Highest priority: JSON content in env var
    json_str = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
    if json_str:
        cred_dict = json.loads(json_str)
        firebase_admin.initialize_app(
            credentials.Certificate(cred_dict),
            firebase_options
        )
        return

    # 2️ Next: path to JSON file in env var
    cred_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if cred_path:
        firebase_admin.initialize_app(
            credentials.Certificate(cred_path),
            firebase_options
        )
        return

    # 3️ Fallback: platform-provided credentials (Cloud Run / GCP)
    firebase_admin.initialize_app(
        options=firebase_options
    )


def create_app():
    
    """
    Flask application factory.
    Creates and configures the Flask app instance.
    """
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024

    # Enable CORS
    origins = [item.strip() for item in os.getenv("CORS_ALLOWED_ORIGINS", "*").split(",") if item.strip()]
    CORS(app, resources={r"/*": {"origins": origins}}, supports_credentials=False,
         allow_headers=["Authorization", "Content-Type", "X-Backend-API-Key"],
         methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"])

    # Initialize Firebase (SAFE)
    init_firebase()

    # Firestore
    db = firestore.client()
    app.config["db"] = db

    # Storage bucket
    bucket = storage.bucket()
    # app.config["bucket"] = bucket   # not necessary as we import storage directly in other modules

    # Register blueprints
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(entries_bp)
    app.register_blueprint(enquiry_bp)
    app.register_blueprint(a2a_bp)

    return app
















 # old code for reference




    # Firebase Admin init (ONLY ONCE)
    # cred = credentials.Certificate("app/firebase_service_account.json")

    # cred_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS" , "app/firebase_service_account.json")

    # if cred_path:
    #     # Explicit service account (local / non-GCP cloud)
    #     cred = credentials.Certificate(cred_path)
    #     firebase_admin.initialize_app(cred)
    # else:
    #     # Platform-provided identity (GCP, etc.)
    #     cred = credentials.ApplicationDefault()
    #     firebase_admin.initialize_app(cred)

    # firebase_admin.initialize_app(
    #         cred,
    #         {
    #             "storageBucket": "campusassist-ai-2026.firebasestorage.app"
    #         }
    #     )


