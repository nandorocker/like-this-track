# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

An Alfred workflow for macOS that toggles whether the currently playing Spotify track is in the user's Liked Songs (like if unliked, unlike if liked). Typing `likeit` in Alfred runs the script and shows the result as a notification.

## Layout

- `src/like_this_track.py`: the workflow script (Spotify auth, `toggle_track`, error handling). Prints `title|message` for the notification step.
- `src/info.plist`: Alfred workflow definition (keyword `likeit`, script step, notification step).
- `src/notificator`: zsh script that builds and shows a notification helper app. It caches the app in `alfred_workflow_cache` and rebuilds only when the icons or script change.
- `src/icon.png`, `icon-16.png`, `icon-32.png`: workflow and notification icons.
- `build.sh`: builds `dist/like-this-track.alfredworkflow`.
- `requirements.lock`: hash-pinned pure-Python wheels that `build.sh` unpacks into the package's `lib/`.
- `src/requirements.txt`: dependencies for local development.
- `tests/test_like_this_track.py`: unit tests. `tests/clear_cache.py` and `tests/debug_env.py` are diagnostic scripts, not tests.
- `.github/workflows/build.yml`: CI that builds the package and runs the tests against the unpacked bundle.

## Development Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r src/requirements.txt
```

Python 3.9 or later is required.

### Common commands

```bash
python -m unittest discover -s tests -v   # run tests (from the repo root)
./build.sh                                # build dist/like-this-track.alfredworkflow
./build.sh clean                          # remove the built package
python tests/debug_env.py                 # check local config without printing secrets
python tests/clear_cache.py               # remove Alfred's Spotify token cache
python tests/clear_cache.py --checkout    # remove the checkout's token cache instead
```

### Running the script from a checkout

```bash
python src/like_this_track.py
```

Without a bundled `lib/`, the script loads `.env` from the repo root and re-executes itself under `venv/bin/python` if it isn't already running there.

## Spotify configuration

- `CLIENT_ID` and `CLIENT_SECRET` come from Alfred's workflow configuration, or from a `.env` file in the repo root when running from a checkout.
- `REDIRECT_URI` is optional and defaults to `http://127.0.0.1:8888/callback`. Spotify requires a loopback IP, not `localhost`, and the URI must be registered in the Spotify app.
- Scopes: `user-library-modify user-read-playback-state user-library-read`.
- The token cache is `.spotify_cache` in `alfred_workflow_data` (a checkout falls back to `src/`). A cache from an older version is migrated automatically.

## Notes

- `dist/`, `venv/`, `.env` and `.spotify_cache` are gitignored.
- Do not commit credentials or token caches.
