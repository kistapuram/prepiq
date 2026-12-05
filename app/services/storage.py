"""Resume file storage. Files get random names and live outside the web root."""
import os
import uuid

from flask import current_app


def save_file(data: bytes, extension: str = "pdf") -> str:
    stored_name = f"{uuid.uuid4().hex}.{extension}"
    with open(path_for(stored_name), "wb") as handle:
        handle.write(data)
    return stored_name


def path_for(stored_name: str) -> str:
    return os.path.join(current_app.config["UPLOAD_FOLDER"], os.path.basename(stored_name))


def remove_file(stored_name: str) -> None:
    try:
        os.remove(path_for(stored_name))
    except FileNotFoundError:
        pass
