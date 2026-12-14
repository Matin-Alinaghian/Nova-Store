"""WSGI entry point for gunicorn: prepare the database, then expose the app."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, init_database  # noqa: E402

# The store keeps its data in data/db.json, so the admin account comes from
# ADMIN_USERNAME and ADMIN_PASSWORD when init_database makes the first row.
init_database()

application = app
