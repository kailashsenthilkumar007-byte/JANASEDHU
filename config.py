
import os
import secrets

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get(
        "SECRET_KEY",
        secrets.token_hex(32)
    )

    DATABASE = os.path.join(
        BASE_DIR, "instance", "janasetu.db"
    )

    UPLOAD_FOLDER = os.path.join(
        BASE_DIR, "static", "uploads"
    )

    MAX_CONTENT_LENGTH = 3 * 1024 * 1024
