"""WSGI entry point for gunicorn: prepare the database, then expose the app."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, init_database  # noqa: E402

init_database()

application = app
