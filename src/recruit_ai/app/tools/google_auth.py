"""One-time helper: sign in to Google and print a refresh token for Calendar access.

Usage (after creating a Desktop-app OAuth client in Google Cloud and putting
GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET in .env):

    python -m recruit_ai.app.tools.google_auth

Then copy the printed GOOGLE_REFRESH_TOKEN line into .env.
"""

import base64
import hashlib
import os
import secrets
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlparse

import requests
from dotenv import load_dotenv

load_dotenv()

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/calendar.events"


def main() -> int:
    client_id = os.getenv("GOOGLE_CLIENT_ID")
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET")

    if not client_id or not client_secret:
        print("Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env first.")
        return 1

    verifier = secrets.token_urlsafe(64)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .rstrip(b"=")
        .decode()
    )
    state = secrets.token_urlsafe(16)
    result: dict = {}
    done = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            query = parse_qs(urlparse(self.path).query)

            if "code" in query or "error" in query:
                result["query"] = query
                done.set()

            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"You can close this tab and return to the terminal.")

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    redirect_uri = f"http://127.0.0.1:{server.server_port}"

    url = AUTH_URL + "?" + urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": SCOPE,
            "access_type": "offline",
            "prompt": "consent",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "state": state,
        }
    )

    threading.Thread(target=server.serve_forever, daemon=True).start()

    print("Opening your browser to sign in to Google.")
    print("If it does not open, visit this address:\n")
    print(url + "\n")
    webbrowser.open(url)

    if not done.wait(timeout=300):
        print("Timed out waiting for the Google sign-in.")
        server.shutdown()
        return 1

    server.shutdown()
    query = result["query"]

    if "error" in query:
        print("Google returned an error:", query["error"][0])
        return 1

    if query.get("state", [""])[0] != state:
        print("State mismatch; aborting.")
        return 1

    response = requests.post(
        TOKEN_URL,
        data={
            "code": query["code"][0],
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
            "code_verifier": verifier,
        },
        timeout=30,
    )

    body = response.json()

    if response.status_code != 200 or "refresh_token" not in body:
        print("Token exchange failed:", body.get("error_description") or body)
        return 1

    print("Success. Add this line to .env, then restart the app:\n")
    print(f"GOOGLE_REFRESH_TOKEN={body['refresh_token']}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
