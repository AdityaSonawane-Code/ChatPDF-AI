
from pathlib import Path

from operations.pdf_operations import (
    merge_pdfs,
    split_pdf,
    rotate_pdf,
    extract_pdf_pages,
    delete_pdf_pages,
    reorder_pdf_pages,
    compress_pdf,
    protect_pdf,
    add_page_numbers,
    extract_pdf_text,
    compare_pdfs,
)

from operations.word_operations import (
    extract_word_text,
    find_replace_word,
    create_word_document,
)

from operations.image_operations import (
    resize_image,
    compress_image,
    rotate_image,
    convert_image,
)


PDF_OPERATIONS = {
    "merge_pdf",
    "split_pdf",
    "rotate_pdf",
    "extract_pdf_pages",
    "delete_pdf_pages",
    "reorder_pdf_pages",
    "compress_pdf",
    "protect_pdf",
    "add_page_numbers",
    "extract_text",
    "compare_pdf",
}

WORD_OPERATIONS = {
    "extract_text",
    "find_replace",
}

IMAGE_OPERATIONS = {
    "resize_image",
    "compress_image",
    "rotate_image",
    "convert_image",
}

IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
}

IMAGE_FORMATS = {
    "PNG": ".png",
    "JPEG": ".jpg",
    "WEBP": ".webp",
}


def _require_integer(value, name, minimum=None, maximum=None):
    """Validate an integer operation parameter."""

    if isinstance(value, bool):
        raise ValueError(f"{name} must be an integer.")

    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be an integer.")

    if isinstance(value, float) and not value.is_integer():
        raise ValueError(f"{name} must be an integer.")

    if isinstance(value, str) and str(number) != value.strip():
        raise ValueError(f"{name} must be an integer.")

    if minimum is not None and number < minimum:
        raise ValueError(f"{name} must be at least {minimum}.")

    if maximum is not None and number > maximum:
        raise ValueError(f"{name} must not exceed {maximum}.")

    return number


def _get_output_path(output_dir, input_path, extension):
    """Create a predictable output path."""

    return output_dir / f"processed_{input_path.stem}{extension}"


def execute_operation(
    operation,
    input_path,
    output_dir,
    parameters=None,
):
    """
    Execute a supported PDF, Word or image operation.

    Returns:
        {"type": "file", "path": "..."}
        {"type": "files", "paths": [...]}
        {"type": "text", "content": "..."}
    """

    if not isinstance(operation, str) or not operation.strip():
        raise ValueError("A valid operation name is required.")

    operation = operation.strip().lower()
    parameters = parameters or {}

    if not isinstance(parameters, dict):
        raise ValueError("Operation parameters must be an object.")

    input_path = Path(input_path)
    output_dir = Path(output_dir)

    output_dir.mkdir(parents=True, exist_ok=True)

    if not input_path.exists():
        raise FileNotFoundError("Uploaded file was not found.")

    if not input_path.is_file():
        raise ValueError("The uploaded path is not a file.")

    extension = input_path.suffix.lower()

    # --------------------------------------------------
    # PDF OPERATIONS
    # --------------------------------------------------

    if extension == ".pdf":

        if operation not in PDF_OPERATIONS:
            raise ValueError(
                f"Operation '{operation}' is not supported for PDF files."
            )

        output_path = _get_output_path(
            output_dir,
            input_path,
            ".pdf",
        )

        if operation == "merge_pdf":
            additional_files = parameters.get("input_files", [])

            if not isinstance(additional_files, (list, tuple)):
                raise ValueError("Additional PDF files must be a list.")

            input_files = [input_path]

            for file_path in additional_files:
                path = Path(file_path)

                if not path.exists() or not path.is_file():
                    raise FileNotFoundError(
                        f"Additional PDF file not found: {path}"
                    )

                if path.suffix.lower() != ".pdf":
                    raise ValueError("Only PDF files can be merged.")

                input_files.append(path)

            if len(input_files) < 2:
                raise ValueError(
                    "Upload at least two PDFs to merge."
                )

            return {
                "type": "file",
                "path": merge_pdfs(input_files, output_path),
            }

        if operation == "rotate_pdf":
            degrees = _require_integer(
                parameters.get("degrees", 90),
                "degrees",
            )

            return {
                "type": "file",
                "path": rotate_pdf(
                    input_path,
                    output_path,
                    degrees=degrees,
                    pages=parameters.get("pages"),
                ),
            }

        if operation == "extract_pdf_pages":
            return {
                "type": "file",
                "path": extract_pdf_pages(
                    input_path,
                    output_path,
                    parameters.get("pages", []),
                ),
            }

        if operation == "split_pdf":
            return {
                "type": "files",
                "paths": split_pdf(
                    input_path,
                    output_dir / "split_pages",
                ),
            }

        if operation == "delete_pdf_pages":
            return {
                "type": "file",
                "path": delete_pdf_pages(
                    input_path,
                    output_path,
                    parameters.get("pages", []),
                ),
            }

        if operation == "reorder_pdf_pages":
            return {
                "type": "file",
                "path": reorder_pdf_pages(
                    input_path,
                    output_path,
                    parameters.get("pages", []),
                ),
            }

        if operation == "compress_pdf":
            return {
                "type": "file",
                "path": compress_pdf(
                    input_path,
                    output_path,
                ),
            }

        if operation == "protect_pdf":
            password = parameters.get("password", "")

            return {
                "type": "file",
                "path": protect_pdf(
                    input_path,
                    output_path,
                    password,
                ),
            }

        if operation == "add_page_numbers":
            return {
                "type": "file",
                "path": add_page_numbers(
                    input_path,
                    output_path,
                ),
            }

        if operation == "extract_text":
            return {
                "type": "text",
                "content": extract_pdf_text(input_path),
            }

        if operation == "compare_pdf":
            second_path = parameters.get("second_file")

            if not second_path:
                raise ValueError(
                    "A second PDF is required for comparison."
                )

            second_path = Path(second_path)

            if not second_path.exists() or not second_path.is_file():
                raise FileNotFoundError(
                    "The second PDF was not found."
                )

            if second_path.suffix.lower() != ".pdf":
                raise ValueError(
                    "The second file must be a PDF."
                )

            comparison = compare_pdfs(
                input_path,
                second_path,
            )

            return {
                "type": "text",
                "content": str(comparison),
            }

    # --------------------------------------------------
    # WORD OPERATIONS
    # --------------------------------------------------

    if extension == ".docx":

        if operation not in WORD_OPERATIONS:
            raise ValueError(
                f"Operation '{operation}' is not supported for Word files."
            )

        output_path = _get_output_path(
            output_dir,
            input_path,
            ".docx",
        )

        if operation == "extract_text":
            return {
                "type": "text",
                "content": extract_word_text(input_path),
            }

        if operation == "find_replace":
            find_text = parameters.get("find_text", "")
            replace_text = parameters.get("replace_text", "")

            if not isinstance(find_text, str) or not find_text:
                raise ValueError(
                    "Provide the text that should be replaced."
                )

            if not isinstance(replace_text, str):
                raise ValueError(
                    "Replacement text must be a string."
                )

            return {
                "type": "file",
                **find_replace_word(
                    input_path,
                    output_path,
                    find_text=find_text,
                    replace_text=replace_text,
                ),
            }

    # --------------------------------------------------
    # CREATE WORD DOCUMENT
    # --------------------------------------------------

    if operation == "create_word":

        text_content = parameters.get("text", "")

        if not isinstance(text_content, str) or not text_content.strip():
            raise ValueError(
                "Provide text to create a Word document."
            )

        return {
            "type": "file",
            "path": create_word_document(
                text=text_content,
                output_path=_get_output_path(
                    output_dir,
                    input_path,
                    ".docx",
                ),
                title=parameters.get("title"),
            ),
        }

    # --------------------------------------------------
    # IMAGE OPERATIONS
    # --------------------------------------------------

    if extension in IMAGE_EXTENSIONS:

        if operation not in IMAGE_OPERATIONS:
            raise ValueError(
                f"Operation '{operation}' is not supported for images."
            )

        output_format = str(
            parameters.get("format", "PNG")
        ).upper()

        if output_format not in IMAGE_FORMATS:
            raise ValueError(
                "Image format must be PNG, JPEG, or WEBP."
            )

        output_path = _get_output_path(
            output_dir,
            input_path,
            IMAGE_FORMATS[output_format],
        )

        if operation == "resize_image":
            width = _require_integer(
                parameters.get("width", 800),
                "width",
                minimum=1,
                maximum=20000,
            )

            height = _require_integer(
                parameters.get("height", 600),
                "height",
                minimum=1,
                maximum=20000,
            )

            result = resize_image(
                input_path,
                output_path,
                width=width,
                height=height,
            )

        elif operation == "compress_image":
            quality = _require_integer(
                parameters.get("quality", 75),
                "quality",
                minimum=1,
                maximum=100,
            )

            result = compress_image(
                input_path,
                output_path,
                quality=quality,
            )

        elif operation == "rotate_image":
            degrees = _require_integer(
                parameters.get("degrees", 90),
                "degrees",
            )

            if degrees not in (90, 180, 270):
                raise ValueError(
                    "Image rotation must be 90, 180, or 270 degrees."
                )

            result = rotate_image(
                input_path,
                output_path,
                degrees=degrees,
            )

        elif operation == "convert_image":
            result = convert_image(
                input_path,
                output_path,
                output_format=output_format,
            )

        return {
            "type": "file",
            "path": result,
        }

    raise ValueError(
        f"Operation '{operation}' is not supported for {extension} files."
    )
