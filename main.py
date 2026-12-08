import logging
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pyrogram import Client, idle
import Config
import timesync
from pyrogram.errors import ApiIdInvalid, ApiIdPublishedFlood, AccessTokenInvalid


logging.basicConfig(
    level=logging.WARNING, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logging.getLogger("pyrogram").setLevel(logging.WARNING)

MAX_START_ATTEMPTS = 4


def create_app() -> Client:
    return Client(
        "Telegraph-Bot",
        api_id=Config.API_ID,
        api_hash=Config.API_HASH,
        bot_token=Config.BOT_TOKEN,
        plugins=dict(root="TelegraphBot"),
    )


class _HealthHandler(BaseHTTPRequestHandler):
    """Tiny health-check page. Render *Web Services* need an open $PORT, otherwise they kill the app."""

    def _send(self, body: bytes, head_only: bool = False):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not head_only:
            self.wfile.write(body)

    def do_GET(self):
        self._send(b"Bot is running")

    def do_HEAD(self):
        self._send(b"Bot is running", head_only=True)

    def log_message(self, *args):  # keep the logs clean
        pass


def start_web_server():
    port = os.environ.get("PORT")
    if not port:  # not needed (e.g. Heroku worker / local run)
        return
    try:
        server = ThreadingHTTPServer(("0.0.0.0", int(port)), _HealthHandler)
    except (ValueError, OSError) as e:
        print(f"Could not start the health-check server on port {port!r}: {e}")
        return
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"Health-check server listening on port {port}")


def is_clock_error(exc: Exception) -> bool:
    text = str(exc).lower()
    return "msg_id too low" in text or "msg_id too high" in text or "client time has to be synchronized" in text


# Run Bot
if __name__ == "__main__":
    start_web_server()
    timesync.sync_clock()  # fixes "[16] msg_id too low, the client time has to be synchronized"

    app = None
    for attempt in range(1, MAX_START_ATTEMPTS + 1):
        app = create_app()
        try:
            app.start()
            break
        except (ApiIdInvalid, ApiIdPublishedFlood):
            raise Exception("Your API_ID/API_HASH is not valid.")
        except AccessTokenInvalid:
            raise Exception("Your BOT_TOKEN is not valid.")
        except Exception as e:
            if attempt < MAX_START_ATTEMPTS and is_clock_error(e):
                print(f"Start failed ({e}). Re-syncing the clock and retrying ({attempt}/{MAX_START_ATTEMPTS - 1})...")
                time.sleep(5 * attempt)
                timesync.sync_clock()
                continue
            raise
    uname = app.get_me().username
    print(f"@{uname} Started Successfully!")
    idle()
    app.stop()
    print("Bot stopped. Alvida!")
