"""WSGI entry point for PythonAnywhere and other WSGI servers.

In PythonAnywhere's Web tab -> WSGI configuration file, import `application`
from this module (or point directly to `app.py`'s `app`).
"""

from app import app as application

__all__ = ["application"]
