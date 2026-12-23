
import unittest
import tempfile
from pathlib import Path

from docx import Document
from PIL import Image
from pypdf import PdfReader
import fitz

from operations.executor import execute_operation


class TestChatPDFAIOperations(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.base = Path(self.temp_dir.name)
        self.output_dir = self.base / "outputs"
        self.output_dir.mkdir()

    def tearDown(self):
        self.temp_dir.cleanup()

    # ==================================================
    # TEST FILE GENERATORS
    # ==================================================

    def create_pdf(self, pages=3, filename="sample.pdf"):
        path = self.base / filename

        pdf = fitz.open()

        for number in range(1, pages + 1):
            page = pdf.new_page()
            page.insert_text(
                (72, 72),
                f"ChatPDF AI test page {number}"
            )

        pdf.save(path)
        pdf.close()

        return path

    def create_word(self):
        path = self.base / "sample.docx"

        document = Document()
        document.add_paragraph("Hello ChatPDF AI")
        document.save(path)

        return path

    def create_image(self):
        path = self.base / "sample.png"

        image = Image.new("RGB", (400, 300), color="blue")
        image.save(path)

        return path

    def read_pdf_text(self, path):
        with fitz.open(path) as pdf:
            return [
                page.get_text()
                for page in pdf
            ]

    # ==================================================
    # PDF TESTS
    # ==================================================

    def test_pdf_merge(self):
        first = self.create_pdf(2, "first.pdf")
        second = self.create_pdf(3, "second.pdf")

        result = execute_operation(
            "merge_pdf",
            first,
            self.output_dir,
            {
                "input_files": [str(second)]
            }
        )

        self.assertEqual(result["type"], "file")
        self.assertTrue(Path(result["path"]).exists())

        with fitz.open(result["path"]) as pdf:
            self.assertEqual(len(pdf), 5)

    def test_pdf_rotation(self):
        source = self.create_pdf()

        result = execute_operation(
            "rotate_pdf",
            source,
            self.output_dir,
            {"degrees": 90}
        )

        self.assertEqual(result["type"], "file")
        self.assertTrue(Path(result["path"]).exists())

        with fitz.open(result["path"]) as pdf:
            self.assertEqual(pdf[0].rotation, 90)

    def test_pdf_split(self):
        source = self.create_pdf(3)

        result = execute_operation(
            "split_pdf",
            source,
            self.output_dir,
            {}
        )

        self.assertEqual(result["type"], "files")
        self.assertEqual(len(result["paths"]), 3)

        for path in result["paths"]:
            self.assertTrue(Path(path).exists())

            with fitz.open(path) as pdf:
                self.assertEqual(len(pdf), 1)

    def test_pdf_extract_pages(self):
        source = self.create_pdf(3)

        result = execute_operation(
            "extract_pdf_pages",
            source,
            self.output_dir,
            {"pages": [1, 2]}
        )

        self.assertEqual(result["type"], "file")
        self.assertTrue(Path(result["path"]).exists())

        with fitz.open(result["path"]) as pdf:
            self.assertEqual(len(pdf), 2)

    def test_pdf_delete_pages(self):
        source = self.create_pdf(3)

        result = execute_operation(
            "delete_pdf_pages",
            source,
            self.output_dir,
            {"pages": [2]}
        )

        self.assertTrue(Path(result["path"]).exists())

        with fitz.open(result["path"]) as pdf:
            self.assertEqual(len(pdf), 2)
            self.assertIn("page 1", pdf[0].get_text())
            self.assertIn("page 3", pdf[1].get_text())

    def test_pdf_reorder_pages(self):
        source = self.create_pdf(3)

        result = execute_operation(
            "reorder_pdf_pages",
            source,
            self.output_dir,
            {"pages": [3, 1, 2]}
        )

        self.assertTrue(Path(result["path"]).exists())

        texts = self.read_pdf_text(result["path"])

        self.assertIn("page 3", texts[0])
        self.assertIn("page 1", texts[1])
        self.assertIn("page 2", texts[2])

    def test_pdf_compress(self):
        source = self.create_pdf()

        result = execute_operation(
            "compress_pdf",
            source,
            self.output_dir,
            {}
        )

        self.assertTrue(Path(result["path"]).exists())

        with fitz.open(result["path"]) as pdf:
            self.assertEqual(len(pdf), 3)

    def test_pdf_protect(self):
        source = self.create_pdf()

        result = execute_operation(
            "protect_pdf",
            source,
            self.output_dir,
            {"password": "TestPassword123"}
        )

        self.assertTrue(Path(result["path"]).exists())

        reader = PdfReader(result["path"])

        self.assertTrue(reader.is_encrypted)

        self.assertEqual(
            reader.decrypt("TestPassword123"),
            2
        )

    def test_pdf_add_page_numbers(self):
        source = self.create_pdf(3)

        result = execute_operation(
            "add_page_numbers",
            source,
            self.output_dir,
            {}
        )

        self.assertTrue(Path(result["path"]).exists())

        with fitz.open(result["path"]) as pdf:
            self.assertEqual(len(pdf), 3)

            for page in pdf:
                self.assertTrue(page.get_text().strip())

    def test_pdf_extract_text(self):
        source = self.create_pdf(3)

        result = execute_operation(
            "extract_text",
            source,
            self.output_dir,
            {}
        )

        self.assertEqual(result["type"], "text")
        self.assertIn(
            "ChatPDF AI test page 1",
            result["content"]
        )
        self.assertIn(
            "ChatPDF AI test page 3",
            result["content"]
        )

    def test_pdf_compare(self):
        first = self.create_pdf(2, "first.pdf")
        second = self.create_pdf(2, "second.pdf")

        result = execute_operation(
            "compare_pdf",
            first,
            self.output_dir,
            {"second_file": str(second)}
        )

        self.assertEqual(result["type"], "text")
        self.assertIn(
            "'same_page_count': True",
            result["content"]
        )
        self.assertIn(
            "'same_text': True",
            result["content"]
        )

    def test_pdf_invalid_page_number(self):
        source = self.create_pdf(3)

        with self.assertRaises(ValueError):
            execute_operation(
                "delete_pdf_pages",
                source,
                self.output_dir,
                {"pages": [10]}
            )

    def test_pdf_invalid_rotation(self):
        source = self.create_pdf()

        with self.assertRaises(ValueError):
            execute_operation(
                "rotate_pdf",
                source,
                self.output_dir,
                {"degrees": 45}
            )

    # ==================================================
    # WORD TESTS
    # ==================================================

    def test_word_extract_text(self):
        source = self.create_word()

        result = execute_operation(
            "extract_text",
            source,
            self.output_dir,
            {}
        )

        self.assertEqual(result["type"], "text")
        self.assertIn(
            "Hello ChatPDF AI",
            result["content"]
        )

    def test_word_find_replace(self):
        source = self.create_word()

        result = execute_operation(
            "find_replace",
            source,
            self.output_dir,
            {
                "find_text": "Hello",
                "replace_text": "Welcome"
            }
        )

        self.assertTrue(
            Path(result["output_path"]).exists()
        )

        document = Document(result["output_path"])

        text = "\n".join(
            paragraph.text
            for paragraph in document.paragraphs
        )

        self.assertIn("Welcome ChatPDF AI", text)

    # ==================================================
    # IMAGE TESTS
    # ==================================================

    def test_image_resize(self):
        source = self.create_image()

        result = execute_operation(
            "resize_image",
            source,
            self.output_dir,
            {
                "width": 200,
                "height": 150
            }
        )

        self.assertTrue(Path(result["path"]).exists())

        with Image.open(result["path"]) as image:
            self.assertEqual(image.size, (200, 150))

    def test_image_compress(self):
        source = self.create_image()

        result = execute_operation(
            "compress_image",
            source,
            self.output_dir,
            {"quality": 50}
        )

        self.assertTrue(Path(result["path"]).exists())

        with Image.open(result["path"]) as image:
            self.assertTrue(image.format)

    def test_image_rotate(self):
        source = self.create_image()

        result = execute_operation(
            "rotate_image",
            source,
            self.output_dir,
            {"degrees": 90}
        )

        self.assertTrue(Path(result["path"]).exists())

        with Image.open(result["path"]) as image:
            self.assertEqual(image.size, (300, 400))

    def test_image_convert(self):
        source = self.create_image()

        result = execute_operation(
            "convert_image",
            source,
            self.output_dir,
            {"format": "JPEG"}
        )

        self.assertTrue(Path(result["path"]).exists())

        with Image.open(result["path"]) as image:
            self.assertEqual(image.format, "JPEG")

    # ==================================================
    # ERROR HANDLING TESTS
    # ==================================================

    def test_missing_input_file(self):
        missing_file = self.base / "missing.pdf"

        with self.assertRaises(FileNotFoundError):
            execute_operation(
                "rotate_pdf",
                missing_file,
                self.output_dir,
                {"degrees": 90}
            )

    def test_unsupported_operation(self):
        source = self.create_pdf()

        with self.assertRaises(ValueError):
            execute_operation(
                "unknown_operation",
                source,
                self.output_dir,
                {}
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
