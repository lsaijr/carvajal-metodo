import os, sys

sys.path.insert(0, os.path.dirname(__file__))

# Punto de entrada para Passenger (InMotion). Railway sigue usando gunicorn.
from app import app as application  # noqa: E402
