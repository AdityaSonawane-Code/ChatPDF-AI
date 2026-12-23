
import json
import os
import re

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

client = genai.Client(api_key=api_key) if api_key else None


# Complete operation catalogue.
# These are recognized capabilities, not necessarily implemented ones.

PDF_OPERATIONS = [
    "merge_pdf",
    "split_pdf",
    "compress_pdf",
    "rotate_pdf",
    "delete_pdf_pages",
    "reorder_pdf_pages",
    "extract_pdf_pages",
    "add_page_numbers",
    "add_watermark",
    "protect_pdf",
    "unlock_pdf",
    "pdf_to_word",
    "convert_pdf_to_images",
    "images_to_pdf",
    "extract_text",
    "summarize",
    "translate",
    "ocr_pdf",
    "compare_pdf",
    "chat_with_pdf",
]

WORD_OPERATIONS = [
    "edit_word",
    "word_to_pdf",
    "pdf_to_word",
    "merge_word",
    "split_word",
    "compress_word",
    "extract_text",
    "find_replace",
    "grammar_correct",
    "rewrite",
    "translate",
    "summarize",
    "generate_notes",
    "extract_key_points",
    "add_page_numbers",
    "add_header_footer",
    "compare_word",
    "chat_with_word",
    "create_word",
    "add_comments",
]

IMAGE_OPERATIONS = [
    "compress_image",
    "resize_image",
    "crop_image",
    "rotate_image",
    "flip_image",
    "convert_image",
    "jpg_to_png",
    "png_to_jpg",
    "image_to_webp",
    "webp_to_png",
    "remove_background",
    "add_watermark",
    "add_text",
    "ocr_image",
    "translate_image_text",
    "enhance_image",
    "adjust_brightness",
    "adjust_contrast",
    "adjust_colors",
    "describe_image",
]

FILE_OPERATIONS = {
    ".pdf": PDF_OPERATIONS,
    ".docx": WORD_OPERATIONS,
    ".jpg": IMAGE_OPERATIONS,
    ".jpeg": IMAGE_OPERATIONS,
    ".png": IMAGE_OPERATIONS,
    ".webp": IMAGE_OPERATIONS,
}


# Only operations connected to the deterministic executor.
EXECUTABLE_OPERATIONS = {
    ".pdf": {
        "merge_pdf",
        "split_pdf",
        "compress_pdf",
        "rotate_pdf",
        "delete_pdf_pages",
        "reorder_pdf_pages",
        "extract_pdf_pages",
        "add_page_numbers",
        "protect_pdf",
        "extract_text",
        "compare_pdf",
    },

    ".docx": {
        "extract_text",
        "find_replace",
    },

    ".jpg": {
        "compress_image",
        "resize_image",
        "rotate_image",
        "convert_image",
    },

    ".jpeg": {
        "compress_image",
        "resize_image",
        "rotate_image",
        "convert_image",
    },

    ".png": {
        "compress_image",
        "resize_image",
        "rotate_image",
        "convert_image",
    },

    ".webp": {
        "compress_image",
        "resize_image",
        "rotate_image",
        "convert_image",
    },
}


def _extract_json(text):
    """Extract JSON safely from an AI response."""

    if not text or not isinstance(text, str):
        raise ValueError("Gemini returned an empty response.")

    text = text.strip()

    if text.startswith("```"):
        text = re.sub(
            r"^```(?:json)?\s*",
            "",
            text,
            flags=re.IGNORECASE,
        )
        text = re.sub(r"\s*```$", "", text)

    try:
        return json.loads(text)

    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", text, re.DOTALL)

    if not match:
        raise ValueError("Gemini did not return valid JSON.")

    try:
        return json.loads(match.group(0))

    except json.JSONDecodeError as exc:
        raise ValueError(
            "Gemini returned malformed JSON."
        ) from exc


def classify_request(user_message, file_type):
    """
    Understand the user's natural-language instruction
    and select a supported file operation.
    """

    if not client:
        raise RuntimeError(
            "Gemini API key is not configured."
        )

    if not isinstance(user_message, str):
        raise ValueError(
            "Please provide an operation instruction."
        )

    user_message = user_message.strip()

    if not user_message:
        raise ValueError(
            "Please provide an operation instruction."
        )

    if not isinstance(file_type, str):
        raise ValueError("Invalid file type.")

    extension = file_type.lower().strip()

    if not extension.startswith("."):
        extension = "." + extension

    allowed_operations = FILE_OPERATIONS.get(
        extension,
        [],
    )

    if not allowed_operations:
        return {
            "operation": "unsupported",
            "needs_clarification": False,
            "clarification": (
                "This file type is not supported."
            ),
            "parameters": {},
        }

    executable_operations = EXECUTABLE_OPERATIONS.get(
        extension,
        set(),
    )

    prompt = f"""
You are the intelligent operation router for ChatPDF AI.

Your job is to understand the user's natural-language
instruction and select the correct file operation.

FILE TYPE:
{extension}

RECOGNIZED OPERATIONS:
{json.dumps(allowed_operations)}

CURRENTLY EXECUTABLE OPERATIONS:
{json.dumps(sorted(executable_operations))}

USER INSTRUCTION:
<user_instruction>
{user_message}
</user_instruction>

Return ONLY valid JSON in this structure:

{{
    "operation": "operation_name",
    "needs_clarification": false,
    "clarification": "",
    "parameters": {{}}
}}

IMPORTANT RULES:

1. Select only from RECOGNIZED OPERATIONS.

2. Never invent an operation.

3. Never claim an operation has already been executed.

4. Only select operations listed under
   CURRENTLY EXECUTABLE OPERATIONS.

5. If the requested operation is recognized but not
   executable, return "unsupported".

6. If essential information is missing, request
   clarification instead of inventing parameters.

7. Do not interpret ordinary document questions
   as file modifications.

8. Use "chat_with_pdf" or "chat_with_word" for
   document questions only if executable. Otherwise
   return "unsupported".

9. Never select "unlock_pdf" to bypass a password
   or access control.

10. For protected PDFs, only accept a password
    supplied by the user for legitimate access.

11. Never invent file paths.

12. Do not claim that additional files were uploaded.

MULTI-FILE PDF OPERATIONS:

For merge_pdf:
- The user must provide at least two PDF files.
- Select "merge_pdf" when the user asks to combine,
  join or merge PDFs.
- Do not invent the additional file paths.
- The backend receives additional uploaded files.

For compare_pdf:
- The user must provide a second PDF file.
- Select "compare_pdf" when the user asks to compare
  two PDF documents.
- Do not invent the second file path.
- The backend receives the second uploaded file.

PDF PARAMETERS:

- "pages": list of 1-based page numbers.
- "degrees": rotation angle: 90, 180 or 270.
- "password": user-provided protection password.
- "target_language": translation language.
- "text": watermark text where supported.
- "page_order": desired page order if applicable.
- For reorder_pdf_pages, use "pages" for the
  desired page sequence.

WORD PARAMETERS:

- "find_text": original text.
- "replace_text": replacement text.
- "target_language": translation language.
- "style": requested rewriting style.
- "header": header content.
- "footer": footer content.

IMAGE PARAMETERS:

- "width": target width in pixels.
- "height": target height in pixels.
- "degrees": rotation angle.
- "format": PNG, JPEG or WEBP.
- "quality": compression quality from 1 to 100.
- "brightness": requested brightness adjustment.
- "contrast": requested contrast adjustment.

If no parameters are needed, return an empty object.

Return JSON only.
"""

    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.1,
        ),
    )

    result = _extract_json(response.text)

    if not isinstance(result, dict):
        raise ValueError(
            "Invalid AI router response."
        )

    operation = result.get("operation")

    if not isinstance(operation, str):
        raise ValueError(
            "AI did not return a valid operation."
        )

    operation = operation.strip().lower()

    if (
        operation not in allowed_operations
        and operation != "unsupported"
    ):
        raise ValueError(
            "AI selected an unavailable operation."
        )

    # Prevent unimplemented operations from reaching
    # the file-processing executor.
    if (
        operation != "unsupported"
        and operation not in executable_operations
    ):
        return {
            "operation": "unsupported",
            "needs_clarification": False,
            "clarification": (
                f"The operation '{operation}' is recognized, "
                "but it is not implemented yet."
            ),
            "parameters": {},
        }

    needs_clarification = result.get(
        "needs_clarification",
        False,
    )

    if not isinstance(needs_clarification, bool):
        raise ValueError(
            "Invalid clarification status."
        )

    clarification = result.get(
        "clarification",
        "",
    )

    parameters = result.get(
        "parameters",
        {},
    )

    if not isinstance(clarification, str):
        raise ValueError(
            "Invalid clarification message."
        )

    if not isinstance(parameters, dict):
        raise ValueError(
            "Invalid operation parameters."
        )

    return {
        "operation": operation,
        "needs_clarification": needs_clarification,
        "clarification": clarification,
        "parameters": parameters,
    }
