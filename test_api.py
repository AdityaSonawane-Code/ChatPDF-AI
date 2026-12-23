
import os
import sys
import unittest
import tempfile

from pathlib import Path
from io import BytesIO
from unittest.mock import patch

import fitz
from docx import Document
from fastapi.testclient import TestClient


# ==================================================
# CONFIGURATION
# ==================================================

PROJECT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = PROJECT_DIR / "backend"

sys.path.insert(0, str(BACKEND_DIR))

# Use a placeholder key. Tests mock all Gemini calls.
os.environ.setdefault("GEMINI_API_KEY", "test-api-key")

import main


# ==================================================
# TEST CLASS
# ==================================================

class TestChatPDFAIAPI(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(main.app)

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.base = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    # ==================================================
    # FILE GENERATORS
    # ==================================================

    def create_pdf(self, filename="sample.pdf", pages=2):
        path = self.base / filename

        pdf = fitz.open()

        for number in range(1, pages + 1):
            page = pdf.new_page()
            page.insert_text(
                (72, 72),
                f"ChatPDF AI API test page {number}"
            )

        pdf.save(path)
        pdf.close()

        return path

    def create_pdf_bytes(self, filename="sample.pdf", pages=2):
        return self.create_pdf(filename, pages).read_bytes()

    def create_docx_bytes(self):
        document = Document()
        document.add_paragraph("Hello ChatPDF AI API")

        buffer = BytesIO()
        document.save(buffer)

        return buffer.getvalue()

    # ==================================================
    # HOME AND HEALTH
    # ==================================================

    def test_home_endpoint(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "success")

    def test_health_endpoint(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "healthy")

    def test_operations_route_registered(self):
        response = self.client.get("/openapi.json")

        self.assertEqual(response.status_code, 200)

        paths = response.json()["paths"]

        self.assertIn("/api/operations", paths)
        self.assertIn("post", paths["/api/operations"])

    # ==================================================
    # DOCUMENT EXTRACTION
    # ==================================================

    def test_extract_pdf(self):
        response = self.client.post(
            "/api/extract",
            files={
                "file": (
                    "sample.pdf",
                    self.create_pdf_bytes(),
                    "application/pdf"
                )
            }
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["type"], "PDF")
        self.assertEqual(data["pages"], 2)

        self.assertIn(
            "ChatPDF AI API test page 1",
            data["text"]
        )

    def test_extract_word(self):
        response = self.client.post(
            "/api/extract",
            files={
                "file": (
                    "sample.docx",
                    self.create_docx_bytes(),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                )
            }
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["type"], "Word")

        self.assertIn(
            "Hello ChatPDF AI API",
            data["text"]
        )

    def test_extract_unsupported_file(self):
        response = self.client.post(
            "/api/extract",
            files={
                "file": (
                    "sample.txt",
                    b"Unsupported file",
                    "text/plain"
                )
            }
        )

        self.assertEqual(response.status_code, 400)

    def test_extract_empty_file(self):
        response = self.client.post(
            "/api/extract",
            files={
                "file": (
                    "empty.pdf",
                    b"",
                    "application/pdf"
                )
            }
        )

        self.assertEqual(response.status_code, 400)

    # ==================================================
    # AI CHAT
    # ==================================================

    @patch("main.client.models.generate_content")
    def test_normal_chat(self, mock_generate):

        mock_generate.return_value = type(
            "MockResponse",
            (),
            {"text": "Hello! I am ChatPDF AI."}
        )()

        response = self.client.post(
            "/api/chat",
            json={
                "document_text": "",
                "message": "Hello"
            }
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["status"], "success")
        self.assertEqual(data["mode"], "normal")
        self.assertIn("ChatPDF AI", data["answer"])

    @patch("main.client.models.generate_content")
    def test_document_chat(self, mock_generate):

        mock_generate.return_value = type(
            "MockResponse",
            (),
            {"text": "The document discusses artificial intelligence."}
        )()

        response = self.client.post(
            "/api/chat",
            json={
                "document_text": "This document discusses artificial intelligence.",
                "message": "Summarize this document."
            }
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["status"], "success")
        self.assertEqual(data["mode"], "document")

        mock_generate.assert_called_once()

    def test_chat_empty_message(self):
        response = self.client.post(
            "/api/chat",
            json={
                "document_text": "",
                "message": "   "
            }
        )

        self.assertEqual(response.status_code, 400)

    # ==================================================
    # SINGLE PDF OPERATION
    # ==================================================

    @patch("main.prepare_download")
    @patch("main.execute_operation")
    @patch("main.classify_request")
    def test_single_pdf_operation(
        self,
        mock_classify,
        mock_execute,
        mock_prepare
    ):

        pdf_bytes = self.create_pdf_bytes()

        mock_classify.return_value = {
            "operation": "rotate_pdf",
            "parameters": {"degrees": 90},
            "needs_clarification": False,
        }

        def fake_execute(
            operation,
            input_path,
            output_dir,
            parameters=None
        ):
            output_path = Path(output_dir) / "rotated.pdf"

            with fitz.open(input_path) as pdf:
                pdf[0].set_rotation(90)
                pdf.save(output_path)

            return {
                "type": "file",
                "path": str(output_path),
            }

        mock_execute.side_effect = fake_execute

        mock_prepare.side_effect = lambda path: {
            "path": str(path),
            "filename": "rotated.pdf",
            "media_type": "application/pdf",
        }

        response = self.client.post(
            "/api/operations",
            data={
                "instruction": "Rotate this PDF by 90 degrees"
            },
            files={
                "file": (
                    "sample.pdf",
                    pdf_bytes,
                    "application/pdf"
                )
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers["content-type"],
            "application/pdf"
        )

        mock_classify.assert_called_once()
        mock_execute.assert_called_once()

    # ==================================================
    # PDF MERGE
    # ==================================================

    @patch("main.prepare_download")
    @patch("main.execute_operation")
    @patch("main.classify_request")
    def test_merge_multiple_pdfs(
        self,
        mock_classify,
        mock_execute,
        mock_prepare
    ):

        first_pdf = self.create_pdf_bytes("first.pdf", 2)
        second_pdf = self.create_pdf_bytes("second.pdf", 3)

        mock_classify.return_value = {
            "operation": "merge_pdf",
            "parameters": {},
            "needs_clarification": False,
        }

        def fake_execute(
            operation,
            input_path,
            output_dir,
            parameters=None
        ):
            self.assertEqual(operation, "merge_pdf")

            self.assertEqual(
                len(parameters["input_files"]),
                1
            )

            output_path = Path(output_dir) / "merged.pdf"

            merged = fitz.open()

            for source in [
                input_path,
                *parameters["input_files"]
            ]:
                with fitz.open(source) as pdf:
                    merged.insert_pdf(pdf)

            merged.save(output_path)
            merged.close()

            return {
                "type": "file",
                "path": str(output_path),
            }

        mock_execute.side_effect = fake_execute

        mock_prepare.side_effect = lambda path: {
            "path": str(path),
            "filename": "merged.pdf",
            "media_type": "application/pdf",
        }

        response = self.client.post(
            "/api/operations",
            data={
                "instruction": "Merge these two PDFs"
            },
            files=[
                (
                    "file",
                    (
                        "first.pdf",
                        first_pdf,
                        "application/pdf"
                    )
                ),
                (
                    "files",
                    (
                        "second.pdf",
                        second_pdf,
                        "application/pdf"
                    )
                ),
            ]
        )

        self.assertEqual(response.status_code, 200)

        with fitz.open(
            stream=response.content,
            filetype="pdf"
        ) as pdf:
            self.assertEqual(len(pdf), 5)

    # ==================================================
    # PDF COMPARISON
    # ==================================================

    @patch("main.execute_operation")
    @patch("main.classify_request")
    def test_compare_multiple_pdfs(
        self,
        mock_classify,
        mock_execute
    ):

        first_pdf = self.create_pdf_bytes("first.pdf", 2)
        second_pdf = self.create_pdf_bytes("second.pdf", 2)

        mock_classify.return_value = {
            "operation": "compare_pdf",
            "parameters": {},
            "needs_clarification": False,
        }

        def fake_execute(
            operation,
            input_path,
            output_dir,
            parameters=None
        ):
            self.assertEqual(operation, "compare_pdf")

            self.assertTrue(
                Path(parameters["second_file"]).is_file()
            )

            return {
                "type": "text",
                "content": "same_page_count: True; same_text: True",
            }

        mock_execute.side_effect = fake_execute

        response = self.client.post(
            "/api/operations",
            data={
                "instruction": "Compare these two PDFs"
            },
            files=[
                (
                    "file",
                    (
                        "first.pdf",
                        first_pdf,
                        "application/pdf"
                    )
                ),
                (
                    "files",
                    (
                        "second.pdf",
                        second_pdf,
                        "application/pdf"
                    )
                ),
            ]
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["status"], "success")
        self.assertEqual(data["operation"], "compare_pdf")
        self.assertIn("same_page_count", data["result"])

    # ==================================================
    # AI CLARIFICATION
    # ==================================================

    @patch("main.classify_request")
    def test_operation_clarification(self, mock_classify):

        mock_classify.return_value = {
            "operation": None,
            "parameters": {},
            "needs_clarification": True,
            "clarification": "Which pages should I rotate?",
        }

        response = self.client.post(
            "/api/operations",
            data={
                "instruction": "Change something in this PDF"
            },
            files={
                "file": (
                    "sample.pdf",
                    self.create_pdf_bytes(),
                    "application/pdf"
                )
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["status"],
            "clarification_required"
        )

    # ==================================================
    # ERROR HANDLING
    # ==================================================

    @patch("main.classify_request")
    def test_unsupported_operation(self, mock_classify):

        mock_classify.return_value = {
            "operation": "unsupported",
            "parameters": {},
            "needs_clarification": False,
            "clarification": "This operation is not supported.",
        }

        response = self.client.post(
            "/api/operations",
            data={
                "instruction": "Do an unsupported operation"
            },
            files={
                "file": (
                    "sample.pdf",
                    self.create_pdf_bytes(),
                    "application/pdf"
                )
            }
        )

        self.assertEqual(response.status_code, 400)

    @patch("main.classify_request")
    def test_merge_without_additional_pdf(self, mock_classify):

        # No Gemini call: operation is mocked.
        mock_classify.return_value = {
            "operation": "merge_pdf",
            "parameters": {},
            "needs_clarification": False,
        }

        response = self.client.post(
            "/api/operations",
            data={
                "instruction": "Merge this PDF"
            },
            files={
                "file": (
                    "sample.pdf",
                    self.create_pdf_bytes(),
                    "application/pdf"
                )
            }
        )

        self.assertEqual(response.status_code, 400)

        self.assertIn(
            "at least two PDFs",
            response.json()["detail"]
        )

        mock_classify.assert_called_once()

    def test_additional_non_pdf_rejected(self):

        response = self.client.post(
            "/api/operations",
            data={
                "instruction": "Merge these files"
            },
            files=[
                (
                    "file",
                    (
                        "first.pdf",
                        self.create_pdf_bytes(),
                        "application/pdf"
                    )
                ),
                (
                    "files",
                    (
                        "second.docx",
                        self.create_docx_bytes(),
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                    )
                ),
            ]
        )

        self.assertEqual(response.status_code, 400)


# ==================================================
# RUN TESTS
# ==================================================

if __name__ == "__main__":
    unittest.main(verbosity=2)
