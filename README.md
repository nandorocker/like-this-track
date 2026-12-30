# Like This Track

An Alfred workflow that toggles whether the song playing on Spotify is in your Liked Songs. Type `likeit` in Alfred to like or unlike the current song and see the result in a notification.

## Setup

You need Alfred with Powerpack, Python 3.9 or later, and a Spotify developer app. Spotify requires an active Premium subscription for the owner of a Development Mode app. [Spotify Web API migration guide](https://developer.spotify.com/documentation/web-api/tutorials/february-2026-migration-guide)

1. Open your app in the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) and add `http://127.0.0.1:8888/callback` to its redirect URIs.
2. Open the `.alfredworkflow` file to install the workflow. To build the file from this checkout, run `./build.sh` and open `dist/like-this-track.alfredworkflow`.
3. In Alfred's workflow configuration, enter the Spotify app's `CLIENT_ID` and `CLIENT_SECRET`.
4. Play a song and run `likeit`. Approve Spotify access in your browser when prompted.

Alfred stores the authorization in its local Workflow Data folder. If Spotify rejects a revoked or expired refresh token, the workflow opens the browser to reconnect.

## Development

```bash
python3 -m venv venv
venv/bin/python -m pip install -r src/requirements.txt
venv/bin/python -m unittest discover -s tests -v
./build.sh
```

For a live development install, symlink `src` into the `workflows` directory inside your active `Alfred.alfredpreferences`. Alfred's sync settings determine the location of that directory.

GitHub Actions checks the workflow and uploads the resulting `.alfredworkflow` package. Update `requirements.lock` when changing the dependencies bundled for distribution.

For local runs, create a `.env` file in the repository root with the following values. The redirect URI must match the one registered with Spotify.

```dotenv
CLIENT_ID=your_spotify_client_id
CLIENT_SECRET=your_spotify_client_secret
REDIRECT_URI=http://127.0.0.1:8888/callback
```

Run `venv/bin/python src/like_this_track.py` to toggle the currently playing song from the terminal.

## Troubleshooting

- **Browser authorization fails**. Confirm the exact redirect URI in the Spotify dashboard. The default callback uses port 8888, which must be free during authorization.
- **Spotify returns HTTP 403**. Check that the Spotify account has access to the developer app and that the app owner has Premium.
- **The workflow reports missing dependencies**. Rebuild and import the package, or install the dependencies into the checkout's `venv` for a symlinked development install.
- **The workflow reports no song**. Resume music playback in Spotify. The workflow supports Spotify catalog tracks.
- **Notifications are missing**. In macOS System Settings → Notifications, allow notifications from **Notificator for Like This Track**. macOS may ask again after the workflow icon changes.

Run `venv/bin/python tests/debug_env.py` to check the checkout's Spotify configuration without printing credentials. To reconnect your Spotify account in Alfred, run `python3 tests/clear_cache.py` and then `likeit`. Pass `--checkout` to clear the separate token used for terminal runs.
