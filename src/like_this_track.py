import os
from pathlib import Path
import secrets
import shutil
import signal
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_REDIRECT_URI = "http://127.0.0.1:8888/callback"
SCOPE = "user-library-modify user-read-playback-state user-library-read"

BUNDLED_LIBS = SCRIPT_DIR / "lib"
if BUNDLED_LIBS.is_dir():
    sys.path.insert(0, str(BUNDLED_LIBS))
elif __name__ == "__main__":
    # Alfred can launch a symlinked checkout with the system Python.
    venv_dir = (SCRIPT_DIR.parent / "venv").resolve()
    venv_python = venv_dir / "bin" / "python"
    if Path(sys.prefix).resolve() != venv_dir and os.access(venv_python, os.X_OK):
        os.execv(venv_python, [str(venv_python), str(SCRIPT_DIR / "like_this_track.py"), *sys.argv[1:]])

try:
    import spotipy
    from dotenv import load_dotenv
    from requests.exceptions import RequestException
    from spotipy.cache_handler import CacheFileHandler
    from spotipy.exceptions import SpotifyException, SpotifyOauthError
    from spotipy.oauth2 import SpotifyOAuth
except ImportError as error:
    print(f"Python dependency import failed in {sys.executable}: {error}", file=sys.stderr)
    DEPENDENCIES_INSTALLED = False
else:
    DEPENDENCIES_INSTALLED = True


def callback_timed_out(_signum, _frame):
    raise TimeoutError


def access_token(auth, cache_path):
    """Refresh the cached token or ask Spotify for a new authorization."""
    try:
        token = auth.validate_token(auth.cache_handler.get_cached_token())
    except SpotifyOauthError as error:
        if error.error != "invalid_grant":
            raise
        cache_path.unlink(missing_ok=True)
        token = None

    if token is not None:
        return token["access_token"]

    previous_handler = signal.signal(signal.SIGALRM, callback_timed_out)
    signal.alarm(120)
    try:
        code = auth.get_authorization_code()
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous_handler)
    return auth.get_access_token(code=code, as_dict=False, check_cache=False)


def spotify_session(client_id, client_secret, redirect_uri):
    legacy_cache = SCRIPT_DIR / ".spotify_cache"
    data_dir = os.environ.get("alfred_workflow_data")
    cache_path = Path(data_dir) / legacy_cache.name if data_dir else legacy_cache
    cache_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if cache_path != legacy_cache and not cache_path.exists() and legacy_cache.is_file():
        shutil.move(legacy_cache, cache_path)

    auth = SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        scope=SCOPE,
        state=secrets.token_urlsafe(32),
        cache_handler=CacheFileHandler(cache_path=str(cache_path)),
        requests_timeout=10,
    )
    return spotipy.Spotify(auth=access_token(auth, cache_path), requests_timeout=10, retries=0)


def toggle_track(sp):
    playback = sp.current_playback()
    if not playback or not playback.get("is_playing"):
        return "🚫 No Track Playing", "Resume Spotify playback and try again."

    track = playback.get("item") or {}
    if track.get("type") != "track" or not track.get("id") or track.get("is_local"):
        return "🚫 Track Unavailable", "Play a Spotify song to toggle its like status."

    tracks = [track["id"]]
    status = sp.current_user_saved_tracks_contains(tracks)
    if not isinstance(status, list) or len(status) != 1 or not isinstance(status[0], bool):
        return "🚫 Spotify Error", "Spotify did not return the song's saved status."

    artists = ", ".join(artist["name"] for artist in track.get("artists", []))
    song = f'{artists} - "{track["name"]}"' if artists else track["name"]
    if status[0]:
        sp.current_user_saved_tracks_delete(tracks)
        return "⚪️ Track Unliked!", f"Removed: {song}"

    sp.current_user_saved_tracks_add(tracks)
    return "🟢 Track Liked!", f"Added: {song}"


def notify(title, message):
    print(f"{title}|{message}")


def main():
    if not DEPENDENCIES_INSTALLED:
        notify("Spotify Dependencies Missing", "See Alfred's debugger for the Python import error and interpreter path.")
        return 1

    if not BUNDLED_LIBS.is_dir():
        load_dotenv(SCRIPT_DIR.parent / ".env")

    client_id = os.getenv("CLIENT_ID")
    client_secret = os.getenv("CLIENT_SECRET")
    redirect_uri = os.getenv("REDIRECT_URI") or DEFAULT_REDIRECT_URI
    if not client_id or not client_secret:
        notify("Spotify Credentials Missing", "Set CLIENT_ID and CLIENT_SECRET in the Alfred workflow settings.")
        return 1

    # Spotipy may create a new token file before changing its permissions.
    os.umask(0o077)
    try:
        sp = spotify_session(client_id, client_secret, redirect_uri)
        notify(*toggle_track(sp))
    except SpotifyOauthError as error:
        if error.error == "access_denied":
            notify("Spotify Authorization Cancelled", "Run likeit to reconnect to Spotify.")
        else:
            notify("Spotify Authorization Failed", f"Check your Spotify app credentials and its redirect URI ({redirect_uri}).")
        return 1
    except SpotifyException as error:
        if error.http_status == 403:
            message = "Check Spotify Premium and the account's access to your Spotify developer app."
        elif error.http_status == 429:
            message = "Spotify is rate limiting requests. Try again later."
        else:
            message = f"Spotify returned HTTP {error.http_status}. Check your Spotify app settings and try again."
        notify("Spotify Request Failed", message)
        return 1
    except RequestException:
        notify("Spotify Connection Failed", "Check your internet connection and try again.")
        return 1
    except TimeoutError:
        notify("Spotify Authorization Timed Out", "Run likeit again and approve access in your browser.")
        return 1
    except EOFError:
        notify("Spotify Redirect Failed", f"Register {DEFAULT_REDIRECT_URI} in your Spotify app and use it in Alfred.")
        return 1
    except OSError:
        notify("Spotify Setup Failed", "Check that the callback port is free and Alfred can write to its workflow data folder.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
