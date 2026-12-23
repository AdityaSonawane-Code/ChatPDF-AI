
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import operation_router


class TestOperationRouter(unittest.TestCase):

    def setUp(self):
        self.generate_content = Mock()

        fake_models = SimpleNamespace(
            generate_content=self.generate_content
        )

        fake_client = SimpleNamespace(
            models=fake_models
        )

        self.client_patch = patch.object(
            operation_router,
            "client",
            fake_client
        )

        self.client_patch.start()
        self.addCleanup(self.client_patch.stop)

    def set_ai_response(self, response):
        self.generate_content.return_value = SimpleNamespace(
            text=response
        )

    def test_pdf_compress(self):
        self.set_ai_response(
            '{"operation":"compress_pdf",'
            '"needs_clarification":false,'
            '"clarification":"",'
            '"parameters":{}}'
        )

        result = operation_router.classify_request(
            "Compress this PDF",
            ".pdf"
        )

        self.assertEqual(result["operation"], "compress_pdf")
        self.assertFalse(result["needs_clarification"])

    def test_pdf_rotate(self):
        self.set_ai_response(
            '{"operation":"rotate_pdf",'
            '"needs_clarification":false,'
            '"clarification":"",'
            '"parameters":{"degrees":90}}'
        )

        result = operation_router.classify_request(
            "Rotate this PDF by 90 degrees",
            ".pdf"
        )

        self.assertEqual(result["operation"], "rotate_pdf")
        self.assertEqual(result["parameters"]["degrees"], 90)

    def test_pdf_merge(self):
        self.set_ai_response(
            '{"operation":"merge_pdf",'
            '"needs_clarification":false,'
            '"clarification":"",'
            '"parameters":{}}'
        )

        result = operation_router.classify_request(
            "Merge these PDF files",
            ".pdf"
        )

        self.assertEqual(result["operation"], "merge_pdf")

    def test_pdf_unimplemented_operation_becomes_unsupported(self):
        self.set_ai_response(
            '{"operation":"add_watermark",'
            '"needs_clarification":false,'
            '"clarification":"",'
            '"parameters":{"text":"Sample"}}'
        )

        result = operation_router.classify_request(
            "Add a watermark",
            ".pdf"
        )

        self.assertEqual(result["operation"], "unsupported")
        self.assertIn("not implemented", result["clarification"])

    def test_pdf_unlock_is_not_executable(self):
        self.set_ai_response(
            '{"operation":"unlock_pdf",'
            '"needs_clarification":false,'
            '"clarification":"",'
            '"parameters":{}}'
        )

        result = operation_router.classify_request(
            "Unlock this PDF",
            ".pdf"
        )

        self.assertEqual(result["operation"], "unsupported")

    def test_word_find_replace(self):
        self.set_ai_response(
            '{"operation":"find_replace",'
            '"needs_clarification":false,'
            '"clarification":"",'
            '"parameters":{"find_text":"old","replace_text":"new"}}'
        )

        result = operation_router.classify_request(
            "Replace old with new",
            ".docx"
        )

        self.assertEqual(result["operation"], "find_replace")
        self.assertEqual(
            result["parameters"]["find_text"],
            "old"
        )
        self.assertEqual(
            result["parameters"]["replace_text"],
            "new"
        )

    def test_word_unimplemented_operation(self):
        self.set_ai_response(
            '{"operation":"grammar_correct",'
            '"needs_clarification":false,'
            '"clarification":"",'
            '"parameters":{}}'
        )

        result = operation_router.classify_request(
            "Correct the grammar",
            ".docx"
        )

        self.assertEqual(result["operation"], "unsupported")

    def test_image_resize(self):
        self.set_ai_response(
            '{"operation":"resize_image",'
            '"needs_clarification":false,'
            '"clarification":"",'
            '"parameters":{"width":800,"height":600}}'
        )

        result = operation_router.classify_request(
            "Resize this image to 800 by 600",
            ".png"
        )

        self.assertEqual(result["operation"], "resize_image")
        self.assertEqual(result["parameters"]["width"], 800)
        self.assertEqual(result["parameters"]["height"], 600)

    def test_image_compress(self):
        self.set_ai_response(
            '{"operation":"compress_image",'
            '"needs_clarification":false,'
            '"clarification":"",'
            '"parameters":{"quality":70}}'
        )

        result = operation_router.classify_request(
            "Compress this image",
            ".jpg"
        )

        self.assertEqual(result["operation"], "compress_image")
        self.assertEqual(result["parameters"]["quality"], 70)

    def test_image_unimplemented_operation(self):
        self.set_ai_response(
            '{"operation":"remove_background",'
            '"needs_clarification":false,'
            '"clarification":"",'
            '"parameters":{}}'
        )

        result = operation_router.classify_request(
            "Remove the background",
            ".png"
        )

        self.assertEqual(result["operation"], "unsupported")

    def test_clarification_required(self):
        self.set_ai_response(
            '{"operation":"rotate_pdf",'
            '"needs_clarification":true,'
            '"clarification":"Which rotation angle do you want?",'
            '"parameters":{}}'
        )

        result = operation_router.classify_request(
            "Rotate this PDF",
            ".pdf"
        )

        self.assertTrue(result["needs_clarification"])
        self.assertIn("rotation angle", result["clarification"])

    def test_unknown_operation_rejected(self):
        self.set_ai_response(
            '{"operation":"delete_everything",'
            '"needs_clarification":false,'
            '"clarification":"",'
            '"parameters":{}}'
        )

        with self.assertRaises(ValueError):
            operation_router.classify_request(
                "Do something",
                ".pdf"
            )

    def test_invalid_json_rejected(self):
        self.set_ai_response("This is not valid JSON")

        with self.assertRaises(ValueError):
            operation_router.classify_request(
                "Compress this PDF",
                ".pdf"
            )

    def test_invalid_parameters_rejected(self):
        self.set_ai_response(
            '{"operation":"compress_pdf",'
            '"needs_clarification":false,'
            '"clarification":"",'
            '"parameters":[]}'
        )

        with self.assertRaises(ValueError):
            operation_router.classify_request(
                "Compress this PDF",
                ".pdf"
            )

    def test_invalid_clarification_status_rejected(self):
        self.set_ai_response(
            '{"operation":"compress_pdf",'
            '"needs_clarification":"yes",'
            '"clarification":"",'
            '"parameters":{}}'
        )

        with self.assertRaises(ValueError):
            operation_router.classify_request(
                "Compress this PDF",
                ".pdf"
            )

    def test_unsupported_file_type(self):
        result = operation_router.classify_request(
            "Compress this file",
            ".txt"
        )

        self.assertEqual(result["operation"], "unsupported")
        self.assertFalse(result["needs_clarification"])
        self.generate_content.assert_not_called()

    def test_empty_instruction_rejected(self):
        with self.assertRaises(ValueError):
            operation_router.classify_request(
                "   ",
                ".pdf"
            )

        self.generate_content.assert_not_called()

    def test_missing_api_client(self):
        with patch.object(operation_router, "client", None):
            with self.assertRaises(RuntimeError):
                operation_router.classify_request(
                    "Compress this PDF",
                    ".pdf"
                )

    def test_json_inside_markdown_code_block(self):
        result = operation_router._extract_json(
            '```json\n{"operation":"compress_pdf"}\n```'
        )

        self.assertEqual(
            result["operation"],
            "compress_pdf"
        )

    def test_json_inside_extra_text(self):
        result = operation_router._extract_json(
            'Result: {"operation":"compress_pdf"} End.'
        )

        self.assertEqual(
            result["operation"],
            "compress_pdf"
        )

    def test_prompt_contains_executable_allowlist(self):
        self.set_ai_response(
            '{"operation":"compress_pdf",'
            '"needs_clarification":false,'
            '"clarification":"",'
            '"parameters":{}}'
        )

        operation_router.classify_request(
            "Compress this PDF",
            ".pdf"
        )

        prompt = self.generate_content.call_args.kwargs["contents"]

        self.assertIn("CURRENTLY EXECUTABLE OPERATIONS", prompt)
        self.assertIn("compress_pdf", prompt)
        self.assertIn("Never invent file paths", prompt)


if __name__ == "__main__":
    unittest.main(verbosity=2)
