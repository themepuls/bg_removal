"""WSGI entry for production (gunicorn, etc.). Run from repo root: gunicorn wsgi:app"""

import os
import sys

_ROOT = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from services.background_removal.app import app  # noqa: E402
