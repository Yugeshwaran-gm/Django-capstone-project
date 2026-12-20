from pathlib import Path

from django.core.exceptions import ValidationError
from PIL import Image

ALLOWED_THUMBNAIL_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_THUMBNAIL_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_THUMBNAIL_SIZE_BYTES = 2 * 1024 * 1024  # 2 MB


def validate_thumbnail_file(file) -> None:
    """Validate uploaded course thumbnail extension, MIME type, size, and image integrity."""
    ext = Path(file.name).suffix.lower()
    if ext not in ALLOWED_THUMBNAIL_EXTENSIONS:
        raise ValidationError(
            f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_THUMBNAIL_EXTENSIONS))}."
        )

    content_type = getattr(file, "content_type", None)
    if content_type and content_type.lower() not in ALLOWED_THUMBNAIL_MIME_TYPES:
        raise ValidationError(f"Unsupported content type '{content_type}'.")

    if file.size > MAX_THUMBNAIL_SIZE_BYTES:
        raise ValidationError("Thumbnail file size must not exceed 2 MB.")

    try:
        pos = file.tell()
        img = Image.open(file)
        img.verify()
        file.seek(pos)
    except Exception as exc:
        raise ValidationError("Uploaded file is not a valid image.") from exc

