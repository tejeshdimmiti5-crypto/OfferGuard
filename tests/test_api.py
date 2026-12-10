import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from api import server


class ApiContractTests(unittest.TestCase):
    def setUp(self):
        server.visits.clear()
        self.client = TestClient(server.app)

    def test_health_reports_optional_services_without_exposing_secrets(self):
        with patch.dict(os.environ, {}, clear=True):
            response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "ok")
        self.assertFalse(body["document_intelligence"])
        self.assertFalse(body["azure_openai"])
        self.assertNotIn("key", str(body).lower())

    def test_text_assessment_returns_deterministic_contract(self):
        response = self.client.post(
            "/api/assess",
            json={"text": "Pay Rs 999 registration fee through UPI.", "language": "en"},
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["outcome"], "RISK_DETECTED")
        self.assertEqual(body["risk"], "HIGH")
        self.assertTrue(body["evidence"])
        self.assertIn("ai_explanation", body)

    def test_empty_text_is_rejected(self):
        response = self.client.post("/api/assess", json={"text": "   "})
        self.assertEqual(response.status_code, 400)

    def test_unsupported_language_is_rejected(self):
        response = self.client.post(
            "/api/assess",
            json={"text": "Interview scheduled Monday.", "language": "fr"},
        )
        self.assertEqual(response.status_code, 422)

    def test_file_requires_configured_document_intelligence(self):
        with patch.dict(os.environ, {}, clear=True):
            response = self.client.post(
                "/api/assess-file",
                files={"file": ("offer.pdf", b"%PDF-1.7 fake", "application/pdf")},
                data={"language": "en"},
            )
        self.assertEqual(response.status_code, 503)
        self.assertIn("not configured", response.json()["detail"])

    def test_file_rejects_mismatched_signature(self):
        response = self.client.post(
            "/api/assess-file",
            files={"file": ("offer.pdf", b"not a pdf", "application/pdf")},
            data={"language": "en"},
        )
        self.assertEqual(response.status_code, 415)

    def test_file_path_extracts_and_assesses_when_azure_is_configured(self):
        with patch.dict(os.environ, {
            "AZURE_DOCINTEL_ENDPOINT": "https://example.cognitiveservices.azure.com",
            "AZURE_DOCINTEL_KEY": "test-only",
        }):
            with patch("extraction.azure_document.read_document", return_value="Pay Rs 999 registration fee through UPI."):
                response = self.client.post(
                    "/api/assess-file",
                    files={"file": ("offer.pdf", b"%PDF-1.7 fake", "application/pdf")},
                    data={"language": "en", "official_listing_verified": "false"},
                )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["outcome"], "RISK_DETECTED")
        self.assertIn("extracted_text", body)

    def test_telugu_and_hindi_fallbacks_are_used_without_azure_openai(self):
        text = "Pay Rs 999 registration fee through UPI."
        for language in ("te", "hi"):
            response = self.client.post(
                "/api/assess",
                json={"text": text, "language": language, "explain": True},
            )
            self.assertEqual(response.status_code, 200)
            explanation = response.json()["ai_explanation"]
            self.assertIsInstance(explanation, dict)
            self.assertTrue(explanation["summary"])


if __name__ == "__main__":
    unittest.main()
