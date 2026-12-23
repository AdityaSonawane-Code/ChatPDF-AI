
from pathlib import Path
from docx import Document


def extract_word_text(input_path):
    """Extract paragraphs and table text from a Word document."""

    document = Document(str(input_path))
    content = []

    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            content.append(paragraph.text)

    for table in document.tables:
        for row in table.rows:
            content.append(" | ".join(cell.text for cell in row.cells))

    return "\n".join(content)


def find_replace_word(input_path, output_path, find_text, replace_text):
    """Find and replace text in Word paragraphs and tables."""

    if not find_text:
        raise ValueError("Text to find cannot be empty.")

    document = Document(str(input_path))
    replacements = 0

    def replace_in_paragraph(paragraph):
        nonlocal replacements

        # Work with the complete paragraph text.
        original = paragraph.text

        if find_text not in original:
            return

        updated = original.replace(find_text, replace_text)
        replacements += original.count(find_text)

        # Replacing paragraph text may reset its character formatting.
        paragraph.text = updated

    for paragraph in document.paragraphs:
        replace_in_paragraph(paragraph)

    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    replace_in_paragraph(paragraph)

    if replacements == 0:
        raise ValueError("The requested text was not found.")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(str(output_path))

    return {
        "output_path": str(output_path),
        "replacements": replacements
    }


def create_word_document(text, output_path, title=None):
    """Create a new Word document from supplied text."""

    document = Document()

    if title:
        document.add_heading(title, level=1)

    for paragraph_text in text.splitlines():
        if paragraph_text.strip():
            document.add_paragraph(paragraph_text)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(str(output_path))

    return str(output_path)
