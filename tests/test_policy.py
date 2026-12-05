import unittest
from datetime import date
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.workflow.policy import classify_topic, detect_conflicts, review_response
from app.workflow.reviewer import review_draft


class PolicyTests(unittest.TestCase):
    def test_topic_classification(self):
        self.assertEqual(classify_topic("minimum attendance percentage"), "attendance")
        self.assertEqual(classify_topic("library book return rules"), "library")
        self.assertEqual(classify_topic("hello"), "other")

    def test_conflict_detected_for_incompatible_values(self):
        evidence = [
            {"entry_id": "a", "metadata": {"policy_key": "attendance_minimum", "policy_value": "75%"}},
            {"entry_id": "b", "metadata": {"policy_key": "attendance_minimum", "policy_value": "80%"}},
        ]
        result = detect_conflicts(evidence, today=date(2026, 1, 1))
        self.assertTrue(result["conflict"])
        self.assertEqual(result["source_ids"], ["a", "b"])

    def test_newer_circular_does_not_silently_override(self):
        evidence = [
            {"entry_id": "a", "metadata": {"issued_at": "2025-01-01", "policy_key": "fee", "policy_value": "100"}},
            {"entry_id": "b", "metadata": {"issued_at": "2026-01-01", "policy_key": "fee", "policy_value": "200"}},
        ]
        self.assertTrue(detect_conflicts(evidence, today=date(2026, 1, 1))["conflict"])

    def test_legacy_text_conflict_is_flagged(self):
        evidence = [
            {"entry_id": "a", "text": "Students must maintain 75% attendance.", "metadata": {"issued_at": "2026-01-01"}},
            {"entry_id": "b", "text": "Minimum attendance required is 80%.", "metadata": {"issued_at": "2026-01-02"}},
        ]
        self.assertTrue(detect_conflicts(evidence, today=date(2026, 1, 3))["conflict"])

    def test_reviewer_never_approves_detected_conflict(self):
        evidence = [
            {"entry_id": "a", "text": "", "metadata": {"issued_at": "2026-01-01", "policy_key": "fee", "policy_value": "100"}},
            {"entry_id": "b", "text": "", "metadata": {"issued_at": "2026-01-02", "policy_key": "fee", "policy_value": "200"}},
        ]
        result = review_draft("What is the fee?", "It is 100", evidence, ["a"])
        self.assertEqual(result["decision"], "conflict_detected")

    def test_expired_or_missing_evidence_needs_staff(self):
        result = review_response("fee?", "The fee is 100", [{"entry_id": "a", "metadata": {"effective_to": "2025-12-31"}}], {"source_ids": ["a"]})
        self.assertEqual(result["decision"], "needs_staff_review")
        missing = review_response("fee?", "", [], {"source_ids": [], "insufficient_evidence": True})
        self.assertEqual(missing["decision"], "needs_staff_review")


if __name__ == "__main__":
    unittest.main()
