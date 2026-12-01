"""Secure certificate upload handling."""
import uuid
from pathlib import Path

from flask import current_app
from werkzeug.utils import secure_filename

# Magic bytes: the extension alone is never trusted.
SIGNATURES = {
    "pdf": (b"%PDF-",),
    "png": (b"\x89PNG\r\n\x1a\n",),
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
}
MIME_TYPES = {
    "pdf": "application/pdf",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
}


class UploadError(ValueError):
    """Raised with a user-friendly message when a file is rejected."""


def save_certificate(file_storage):
    """Validate and store an uploaded certificate.

    Returns a dict ready to be inserted into the `certificates` table.
    """
    if file_storage is None or not file_storage.filename:
        raise UploadError("Please choose a certificate file to upload.")

    cfg = current_app.config
    original = secure_filename(file_storage.filename) or "certificate"
    ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if ext not in cfg["ALLOWED_EXTENSIONS"]:
        raise UploadError("Unsupported file type. Upload a PDF, JPG, JPEG or PNG file.")

    head = file_storage.stream.read(16)
    file_storage.stream.seek(0)
    if not any(head.startswith(sig) for sig in SIGNATURES[ext]):
        raise UploadError("The file content does not match its extension. Upload a genuine PDF, JPG or PNG.")

    stored = f"{uuid.uuid4().hex}.{ext}"
    folder = Path(cfg["UPLOAD_FOLDER"])
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / stored
    file_storage.save(dest)

    size = dest.stat().st_size
    if size == 0:
        dest.unlink(missing_ok=True)
        raise UploadError("The uploaded file is empty.")
    if size > cfg["MAX_FILE_SIZE"]:
        dest.unlink(missing_ok=True)
        raise UploadError(f"File is too large. Maximum size is {cfg['MAX_FILE_SIZE'] // (1024 * 1024)} MB.")

    return {
        "original_filename": original[:255],
        "stored_filename": stored,
        "file_path": f"uploads/certificates/{stored}",
        "file_size": size,
        "mime_type": MIME_TYPES[ext],
    }


def delete_stored_file(stored_filename):
    """Remove a file from the upload folder (basename only -> no traversal)."""
    if not stored_filename:
        return
    path = Path(current_app.config["UPLOAD_FOLDER"]) / Path(stored_filename).name
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass
