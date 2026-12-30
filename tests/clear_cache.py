#!/usr/bin/env python3
"""Remove the Spotify authorization cache for this workflow."""
import argparse
import os
from pathlib import Path
import plistlib


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--checkout", action="store_true", help="Clear the checkout's terminal cache instead of Alfred's.")
args = parser.parse_args()

source = Path(__file__).resolve().parents[1] / "src"
if args.checkout:
    data_dir = source
else:
    bundle_id = plistlib.loads((source / "info.plist").read_bytes())["bundleid"]
    alfred_data = os.environ.get("alfred_workflow_data")
    data_dir = Path(alfred_data) if alfred_data else (
        Path.home() / "Library" / "Application Support" / "Alfred" / "Workflow Data" / bundle_id
    )

cache = data_dir / ".spotify_cache"
try:
    cache.unlink()
except FileNotFoundError:
    print(f"No Spotify token cache at {cache}")
else:
    print(f"Removed Spotify token cache at {cache}")
