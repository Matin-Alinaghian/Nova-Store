import os
import sys

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(PROJECT_DIR, 'backend')
sys.path.insert(0, PROJECT_DIR)
sys.path.insert(0, BACKEND_DIR)

from app import app as application

try:
    from app import init_database
    init_database()
except Exception:
    pass
