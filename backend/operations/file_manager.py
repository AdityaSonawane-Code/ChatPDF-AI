
from pathlib import Path
import zipfile


def prepare_download(file_path):
    """Prepare a single processed file for download."""

    path = Path(file_path)

    if not path.exists() or not path.is_file():
        raise FileNotFoundError("Processed file does not exist.")

    return {
        "filename": path.name,
        "path": str(path),
        "media_type": "application/octet-stream",
    }


def prepare_multiple_downloads(file_paths, output_dir):
    """Package multiple processed files into a ZIP archive."""

    paths = [Path(path) for path in file_paths]

    if not paths:
        raise ValueError("No files are available for download.")

    for path in paths:
        if not path.exists() or not path.is_file():
            raise FileNotFoundError(f"File not found: {path.name}")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    zip_path = output_dir / "processed_files.zip"

    with zipfile.ZipFile(
        zip_path,
        "w",
        compression=zipfile.ZIP_DEFLATED
    ) as archive:

        for path in paths:
            archive.write(path, arcname=path.name)

    return {
        "filename": zip_path.name,
        "path": str(zip_path),
        "media_type": "application/zip",
    }
