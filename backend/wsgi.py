"""WSGI entry point for gunicorn: prepare the database, then expose the app."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from werkzeug.security import generate_password_hash  # noqa: E402

from app import app, get_db_connection, init_database  # noqa: E402


def sync_admin_password() -> None:
    """Make the admin account use the password from the environment."""
    username = (os.getenv("ADMIN_USERNAME") or "").strip()
    password = os.getenv("ADMIN_PASSWORD") or ""
    if not username or not password:
        return
    connection = get_db_connection()
    if not connection:
        return
    try:
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE users SET password = %s, is_admin = TRUE WHERE username = %s",
            (generate_password_hash(password), username),
        )
        connection.commit()
        cursor.close()
    finally:
        connection.close()


init_database()
sync_admin_password()

application = app
