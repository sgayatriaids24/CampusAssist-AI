import unittest
from unittest.mock import patch
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from flask import Flask, jsonify

from app.workflow.a2a_agent import a2a_bp
from app.auth.firebase_auth import require_firebase_auth


class FakeDoc:
    exists = True
    def to_dict(self): return {"role": "student"}

class FakeUsers:
    def document(self, _uid): return self
    def get(self): return FakeDoc()

class FakeDB:
    def collection(self, _name): return FakeUsers()


class ProtocolAndAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.config["db"] = FakeDB()
        self.app.register_blueprint(a2a_bp)

        @self.app.get("/staff-only")
        @require_firebase_auth(required_role="admin")
        def staff_only(): return jsonify({"ok": True})

        self.client = self.app.test_client()

    def test_agent_card_discovery(self):
        response = self.client.get("/.well-known/agent-card.json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["protocolVersion"], "0.3.0")
        self.assertEqual(response.json["preferredTransport"], "JSONRPC")

    def test_a2a_message_send_returns_task(self):
        body = {"jsonrpc": "2.0", "id": "req-1", "method": "message/send", "params": {
            "message": {"messageId": "msg-1", "role": "user", "parts": [{"kind": "text", "text": "{\"question\":\"fees?\",\"evidence\":[]}"}]}
        }}
        response = self.client.post("/a2a", json=body)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["id"], "req-1")
        self.assertEqual(response.json["result"]["status"]["state"], "completed")

    @patch("app.auth.firebase_auth.auth.verify_id_token", return_value={"uid": "student-1", "email": "s@example.edu"})
    def test_student_cannot_access_staff_route(self, _verify):
        response = self.client.get("/staff-only", headers={"Authorization": "Bearer token"})
        self.assertEqual(response.status_code, 403)

    def test_missing_token_is_rejected(self):
        response = self.client.get("/staff-only")
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__": unittest.main()
