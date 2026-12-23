
from pathlib import Path
from PIL import Image, ImageOps


SUPPORTED_FORMATS = {
    "JPEG": "JPEG",
    "JPG": "JPEG",
    "PNG": "PNG",
    "WEBP": "WEBP"
}


def resize_image(input_path, output_path, width, height):
    """Resize an image to the requested dimensions."""

    if width <= 0 or height <= 0:
        raise ValueError("Width and height must be positive.")

    with Image.open(input_path) as image:
        image = ImageOps.exif_transpose(image)
        resized = image.resize((width, height), Image.Resampling.LANCZOS)

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        resized.save(output_path)

    return str(output_path)


def compress_image(input_path, output_path, quality=75):
    """Reduce image file size using format-appropriate compression."""

    if not 1 <= quality <= 95:
        raise ValueError("Quality must be between 1 and 95.")

    with Image.open(input_path) as image:
        image = ImageOps.exif_transpose(image)

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        image_format = image.format or "JPEG"

        if image_format.upper() in ("JPEG", "JPG"):
            if image.mode not in ("RGB", "L"):
                image = image.convert("RGB")

            image.save(output_path, "JPEG", quality=quality, optimize=True)

        elif image_format.upper() == "PNG":
            image.save(output_path, "PNG", optimize=True)

        elif image_format.upper() == "WEBP":
            image.save(output_path, "WEBP", quality=quality, method=6)

        else:
            raise ValueError("This image format is not supported.")

    return str(output_path)


def rotate_image(input_path, output_path, degrees=90):
    """Rotate an image by 90, 180, or 270 degrees."""

    if degrees not in (90, 180, 270):
        raise ValueError("Rotation must be 90, 180, or 270 degrees.")

    with Image.open(input_path) as image:
        image = ImageOps.exif_transpose(image)
        rotated = image.rotate(degrees, expand=True)

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        rotated.save(output_path)

    return str(output_path)


def convert_image(input_path, output_path, output_format):
    """Convert an image to JPEG, PNG, or WEBP."""

    output_format = output_format.upper()

    if output_format not in SUPPORTED_FORMATS:
        raise ValueError("Choose JPEG, PNG, or WEBP.")

    with Image.open(input_path) as image:
        image = ImageOps.exif_transpose(image)

        if output_format == "JPEG":
            image = image.convert("RGB")

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        image.save(output_path, format=SUPPORTED_FORMATS[output_format])

    return str(output_path)
