#!/usr/bin/env python3
"""Check local Spotify configuration without printing credential values."""
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit

from dotenv import dotenv_values


repo = Path(__file__).resolve().parents[1]
config = {**dotenv_values(repo / ".env"), **os.environ}
print(f"Python: {sys.executable}")

missing = False
for name in ("CLIENT_ID", "CLIENT_SECRET"):
    configured = bool(config.get(name))
    print(f"{name}: {'configured' if configured else 'missing'}")
    missing |= not configured

redirect = config.get("REDIRECT_URI")
if not redirect:
    print("REDIRECT_URI: using the workflow default")
    valid_redirect = True
else:
    try:
        uri = urlsplit(redirect)
        valid_redirect = uri.scheme == "http" and uri.hostname == "127.0.0.1" and bool(uri.port)
    except ValueError:
        valid_redirect = False
    print(f"REDIRECT_URI: {'custom loopback callback' if valid_redirect else 'expected http://127.0.0.1:<port>/callback'}")

sys.exit(0 if valid_redirect and not missing else 1)
