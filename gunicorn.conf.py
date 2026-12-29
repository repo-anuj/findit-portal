"""Gunicorn production configuration for FindIt.

Reads PORT directly from the environment in Python so hosts that execute
start commands without a shell (e.g., Railway/Railpack) never fail on `${PORT}`.

Single worker with threads ensures the custom in-memory HashTable and
SinglyLinkedList stay synchronized across every request.
"""

import os

bind = f"0.0.0.0:{os.environ.get('PORT', '5000')}"
workers = 1
threads = 4
timeout = 120
accesslog = "-"
errorlog = "-"
