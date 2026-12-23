
from pathlib import Path
from io import BytesIO

from pypdf import PdfReader, PdfWriter


def _get_reader(input_path):
    """Open and validate a PDF file."""

    input_path = Path(input_path)

    if not input_path.exists():
        raise FileNotFoundError(f"PDF file not found: {input_path}")

    if not input_path.is_file():
        raise ValueError("The supplied PDF path is not a file.")

    reader = PdfReader(str(input_path))

    if reader.is_encrypted:
        raise ValueError(
            "Encrypted PDFs are not supported. "
            "Provide an accessible PDF."
        )

    if len(reader.pages) == 0:
        raise ValueError("The PDF contains no pages.")

    return reader


def _save_pdf(writer, output_path):
    """Save a PDF writer to disk."""

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("wb") as output_file:
        writer.write(output_file)

    return str(output_path)


def _validate_pages(pages, total_pages):
    """Validate one-based PDF page numbers."""

    if not isinstance(pages, (list, tuple, set)):
        raise ValueError("Page numbers must be provided as a list.")

    if not pages:
        raise ValueError("Provide at least one page number.")

    validated = []

    for page in pages:
        if isinstance(page, bool) or not isinstance(page, int):
            raise ValueError("Page numbers must be integers.")

        if page < 1 or page > total_pages:
            raise ValueError(
                f"Page number {page} is outside the valid range "
                f"1 to {total_pages}."
            )

        validated.append(page)

    return validated


def merge_pdfs(input_paths, output_path):
    """Combine multiple PDFs into one."""

    if not isinstance(input_paths, (list, tuple)) or len(input_paths) < 2:
        raise ValueError("Upload at least two PDFs to merge.")

    writer = PdfWriter()

    for file_path in input_paths:
        reader = _get_reader(file_path)

        for page in reader.pages:
            writer.add_page(page)

    return _save_pdf(writer, output_path)


def rotate_pdf(input_path, output_path, degrees=90, pages=None):
    """Rotate selected pages. Page numbers start at 1."""

    if isinstance(degrees, bool) or degrees not in (90, 180, 270):
        raise ValueError("Rotation must be 90, 180, or 270 degrees.")

    reader = _get_reader(input_path)
    writer = PdfWriter()

    selected = None

    if pages is not None:
        selected = set(_validate_pages(pages, len(reader.pages)))

    for number, page in enumerate(reader.pages, start=1):
        writer.add_page(page)

        if selected is None or number in selected:
            writer.pages[-1].rotate(degrees)

    return _save_pdf(writer, output_path)


def extract_pdf_pages(input_path, output_path, pages):
    """Extract selected pages. Page numbers start at 1."""

    reader = _get_reader(input_path)
    selected = _validate_pages(pages, len(reader.pages))

    writer = PdfWriter()

    for number in selected:
        writer.add_page(reader.pages[number - 1])

    return _save_pdf(writer, output_path)


def split_pdf(input_path, output_directory):
    """Create one PDF for every page."""

    reader = _get_reader(input_path)

    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)

    created_files = []

    for number, page in enumerate(reader.pages, start=1):
        writer = PdfWriter()
        writer.add_page(page)

        output_path = output_directory / f"page_{number}.pdf"
        _save_pdf(writer, output_path)

        created_files.append(str(output_path))

    return created_files


def delete_pdf_pages(input_path, output_path, pages):
    """Delete selected pages. Page numbers start at 1."""

    reader = _get_reader(input_path)
    selected = set(_validate_pages(pages, len(reader.pages)))

    if len(selected) >= len(reader.pages):
        raise ValueError("A PDF must retain at least one page.")

    writer = PdfWriter()

    for number, page in enumerate(reader.pages, start=1):
        if number not in selected:
            writer.add_page(page)

    return _save_pdf(writer, output_path)


def reorder_pdf_pages(input_path, output_path, pages):
    """Reorder pages using a one-based page-number sequence."""

    reader = _get_reader(input_path)

    if not isinstance(pages, (list, tuple)):
        raise ValueError("Provide the desired page order as a list.")

    if (
        len(pages) != len(reader.pages)
        or any(
            isinstance(page, bool) or not isinstance(page, int)
            for page in pages
        )
        or sorted(pages) != list(range(1, len(reader.pages) + 1))
    ):
        raise ValueError(
            "Page order must contain every page number exactly once."
        )

    writer = PdfWriter()

    for number in pages:
        writer.add_page(reader.pages[number - 1])

    return _save_pdf(writer, output_path)


def compress_pdf(input_path, output_path):
    """Apply available PDF content compression."""

    reader = _get_reader(input_path)
    writer = PdfWriter()

    for page in reader.pages:
        writer.add_page(page)
        writer.pages[-1].compress_content_streams()

    return _save_pdf(writer, output_path)


def protect_pdf(input_path, output_path, password):
    """Encrypt a PDF using a password supplied by its owner."""

    if not isinstance(password, str) or not password.strip():
        raise ValueError("A non-empty password is required.")

    reader = _get_reader(input_path)
    writer = PdfWriter()

    for page in reader.pages:
        writer.add_page(page)

    writer.encrypt(password)

    return _save_pdf(writer, output_path)


def add_page_numbers(input_path, output_path):
    """Add page numbers to every PDF page."""

    from reportlab.pdfgen import canvas

    reader = _get_reader(input_path)
    writer = PdfWriter()

    for number, original_page in enumerate(reader.pages, start=1):
        width = float(original_page.mediabox.width)
        height = float(original_page.mediabox.height)

        buffer = BytesIO()

        pdf_canvas = canvas.Canvas(
            buffer,
            pagesize=(width, height)
        )

        pdf_canvas.setFont("Helvetica", 10)
        pdf_canvas.drawCentredString(
            width / 2,
            20,
            str(number)
        )

        pdf_canvas.save()
        buffer.seek(0)

        overlay_reader = PdfReader(buffer)
        overlay_page = overlay_reader.pages[0]

        # Important: attach the page to the writer FIRST.
        writer.add_page(original_page)

        # Merge into the writer-owned page to avoid pypdf errors.
        writer.pages[-1].merge_page(overlay_page)

    return _save_pdf(writer, output_path)


def extract_pdf_text(input_path):
    """Extract readable text from a PDF."""

    reader = _get_reader(input_path)

    return "\n".join(
        page.extract_text() or ""
        for page in reader.pages
    )


def compare_pdfs(first_path, second_path):
    """Compare PDF page counts and extracted text."""

    first = _get_reader(first_path)
    second = _get_reader(second_path)

    first_text = [
        page.extract_text() or ""
        for page in first.pages
    ]

    second_text = [
        page.extract_text() or ""
        for page in second.pages
    ]

    return {
        "same_page_count": len(first.pages) == len(second.pages),
        "same_text": first_text == second_text,
        "first_page_count": len(first.pages),
        "second_page_count": len(second.pages),
    }
