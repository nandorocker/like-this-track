import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from requests import Response, Session
from spotipy import Spotify
from spotipy.cache_handler import CacheFileHandler
from spotipy.exceptions import SpotifyOauthError
from spotipy.oauth2 import SpotifyOAuth

from src.like_this_track import DEFAULT_REDIRECT_URI, SCOPE, access_token, toggle_track


def response(status, body):
    result = Response()
    result.status_code = status
    result._content = json.dumps(body).encode()
    return result


class AuthorizationTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cache = Path(temp.name) / ".spotify_cache"
        self.cached_token = {
            "access_token": "expired",
            "refresh_token": "cached",
            "expires_at": 0,
            "scope": SCOPE,
        }
        self.cache.write_text(json.dumps(self.cached_token))
        self.auth = SpotifyOAuth(
            client_id="test-id",
            client_secret="test-secret",
            redirect_uri=DEFAULT_REDIRECT_URI,
            scope=SCOPE,
            cache_handler=CacheFileHandler(cache_path=str(self.cache)),
        )
        self.auth.get_authorization_code = Mock(return_value="authorization-code")
        self.auth._session.post = Mock()

    def test_rejected_refresh_reauthorizes_once_and_saves_new_token(self):
        self.auth._session.post.side_effect = [
            response(400, {"error": "invalid_grant", "error_description": "Refresh token revoked"}),
            response(200, {"access_token": "fresh", "refresh_token": "new", "expires_in": 3600}),
        ]

        self.assertEqual(access_token(self.auth, self.cache), "fresh")
        self.assertEqual(json.loads(self.cache.read_text())["refresh_token"], "new")
        self.auth.get_authorization_code.assert_called_once_with()
        grants = [call.kwargs["data"]["grant_type"] for call in self.auth._session.post.call_args_list]
        self.assertEqual(grants, ["refresh_token", "authorization_code"])

    def test_other_refresh_errors_preserve_cache(self):
        self.auth._session.post.return_value = response(400, {"error": "invalid_client"})

        with self.assertRaises(SpotifyOauthError):
            access_token(self.auth, self.cache)

        self.assertEqual(json.loads(self.cache.read_text()), self.cached_token)
        self.auth.get_authorization_code.assert_not_called()


class TrackTests(unittest.TestCase):
    def test_toggle_uses_spotify_library_endpoints(self):
        for saved in (True, False):
            with self.subTest(saved=saved):
                session = Mock(spec=Session)
                session.request.side_effect = [
                    response(200, {"is_playing": True, "item": {
                        "type": "track", "id": "123", "name": "Track", "artists": [{"name": "Artist"}],
                    }}),
                    response(200, [saved]),
                    response(200, {}),
                ]
                spotify = Spotify(auth="test-token", requests_session=session)

                title, _ = toggle_track(spotify)

                calls = session.request.call_args_list
                self.assertEqual([call.args[0] for call in calls], ["GET", "GET", "DELETE" if saved else "PUT"])
                self.assertTrue(calls[1].args[1].endswith("/me/library/contains"))
                self.assertTrue(calls[2].args[1].endswith("/me/library"))
                self.assertEqual(calls[2].kwargs["params"], {"uris": "spotify:track:123"})
                self.assertIn("Unliked" if saved else "Liked", title)

    def test_unavailable_playback_never_calls_library(self):
        for playback in (
            None,
            {"is_playing": False},
            {"is_playing": True, "item": {"type": "episode"}},
            {"is_playing": True, "item": {"type": "track", "is_local": True, "id": "123"}},
        ):
            with self.subTest(playback=playback):
                spotify = Mock()
                spotify.current_playback.return_value = playback
                toggle_track(spotify)
                self.assertEqual(len(spotify.method_calls), 1)


class AlfredWorkflowTests(unittest.TestCase):
    def test_checkout_launcher_resolves_venv_from_symlinked_workflow(self):
        source = Path(__file__).resolve().parents[1] / "src" / "like_this_track.py"
        with TemporaryDirectory() as temp:
            checkout = Path(temp, "checkout", "src")
            checkout.mkdir(parents=True)
            shutil.copyfile(source, checkout / source.name)
            workflow = Path(temp, "workflow")
            workflow.symlink_to(checkout, target_is_directory=True)

            venv_python = checkout.parent / "venv" / "bin" / "python"
            venv_python.parent.mkdir(parents=True)
            venv_python.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
            venv_python.chmod(0o700)

            result = subprocess.check_output(
                [sys.executable, source.name], cwd=workflow, text=True,
            )
            self.assertEqual(Path(result.strip()), (checkout / source.name).resolve())

    def test_notification_keeps_message_and_handles_unstructured_errors(self):
        plist = Path(__file__).resolve().parents[1] / "src" / "info.plist"
        objects = plistlib.loads(plist.read_bytes())["objects"]
        script = next(obj["config"]["script"] for obj in objects if "notificator" in obj["config"].get("script", ""))

        with TemporaryDirectory() as temp:
            Path(temp, "notificator").write_text('printf "%s\\n" "$2" "$4"\n')
            for output, expected in (
                ("Liked|Artist | Track", ["Liked", "Artist | Track"]),
                ("An authentication error", ["Like This Track", "An authentication error"]),
                ("", ["Like This Track", "The workflow returned no result. Check the Alfred debugger."]),
            ):
                with self.subTest(output=output):
                    result = subprocess.check_output(
                        ["/bin/bash", "-c", script, "notification", output], cwd=temp, text=True,
                    )
                    self.assertEqual(result.splitlines(), expected)


class DiagnosticTests(unittest.TestCase):
    def test_cache_reset_only_removes_alfreds_spotify_token(self):
        script = Path(__file__).with_name("clear_cache.py").resolve()
        with TemporaryDirectory() as temp:
            data = Path(temp, "workflow data")
            data.mkdir()
            spotify_token = data / ".spotify_cache"
            unrelated = Path(temp, ".cache-other-tool")
            spotify_token.touch()
            unrelated.touch()

            subprocess.run(
                [sys.executable, str(script)], cwd=temp, check=True, capture_output=True,
                env={**os.environ, "alfred_workflow_data": str(data)},
            )
            self.assertFalse(spotify_token.exists())
            self.assertTrue(unrelated.exists())

    def test_configuration_check_reports_presence_without_credential_values(self):
        script = Path(__file__).with_name("debug_env.py").resolve()
        result = subprocess.check_output(
            [sys.executable, str(script)], text=True,
            env={
                **os.environ,
                "CLIENT_ID": "example-client-id",
                "CLIENT_SECRET": "example-client-secret",
                "REDIRECT_URI": DEFAULT_REDIRECT_URI,
            },
        )
        self.assertIn("CLIENT_ID: configured", result)
        self.assertIn("CLIENT_SECRET: configured", result)
        self.assertNotIn("example", result)
