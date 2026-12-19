import uuid
from pathlib import Path

from django.conf import settings


def storage_root():
    root = Path(settings.MEDIA_STUDIO_ROOT).resolve()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    return root


def resolve_storage_key(key):
    root = storage_root()
    path = (root / key).resolve()

    if not path.is_relative_to(root) or path == root:
        raise ValueError("Invalid storage path.")

    return path


def create_storage_key(category, extension):
    allowed = {
        "assets",
        "exports",
        "temporary",
        "thumbnails",
    }

    if category not in allowed:
        raise ValueError("Invalid storage category.")

    extension = extension.lower().lstrip(".")

    if not extension.isalnum() or len(extension) > 10:
        raise ValueError("Invalid file extension.")

    key = f"{category}/{uuid.uuid4().hex}.{extension}"

    path = resolve_storage_key(key)
    path.parent.mkdir(parents=True, exist_ok=True)

    return key


def save_uploaded_file(upload, category="assets"):
    maximum = settings.MEDIA_STUDIO_MAX_UPLOAD_BYTES

    if upload.size > maximum:
        raise ValueError("File exceeds upload limit.")

    extension = Path(upload.name).suffix

    key = create_storage_key(category, extension)
    destination = resolve_storage_key(key)

    written = 0

    try:
        with destination.open("xb") as output:
            for chunk in upload.chunks():
                written += len(chunk)

                if written > maximum:
                    raise ValueError("Upload exceeds size limit.")

                output.write(chunk)

        destination.chmod(0o600)

    except Exception:
        destination.unlink(missing_ok=True)
        raise

    return key


def delete_storage_file(key):
    resolve_storage_key(key).unlink(missing_ok=True)
