"""Isolate the demo database per signed browser session on each function instance."""
import secrets
import sqlite3
import tempfile
import time
from pathlib import Path
from threading import Lock

from flask import abort, has_request_context, request, session
from sqlalchemy.pool import NullPool

sample = Path(__file__).parent / "data" / "vercel-demo.sqlite"
storage = Path(tempfile.mkdtemp(prefix="caros-"))
lock = Lock()


def connect():
    if has_request_context():
        if "demo_id" not in session:
            session["demo_id"] = secrets.token_hex(20)
        name = session["demo_id"]
    else:
        name = "startup"
    target = storage / (name + ".db")
    with lock:
        if not target.exists():
            for old in storage.glob("*.db"):
                if old.stat().st_mtime < time.time() - 3600:
                    old.unlink(missing_ok=True)
            if len(list(storage.glob("*.db"))) >= 128:
                abort(503)
            target.write_bytes(sample.read_bytes())
        target.touch()
    return sqlite3.connect(target, check_same_thread=False)


def configure_demo(app):
    app.config.update(
        PUBLIC_DEMO=True,
        SECRET_KEY=secrets.token_hex(32),
        SQLALCHEMY_DATABASE_URI="sqlite:///" + str(storage / "demo.db"),
        SQLALCHEMY_ENGINE_OPTIONS={"creator": connect, "poolclass": NullPool},
        DRIVER_LICENSE_UPLOAD_FOLDER=str(storage / "uploads"),
        MAX_CONTENT_LENGTH=1024 * 1024,
        SESSION_COOKIE_SECURE=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )

    @app.before_request
    def block_uploads():
        if request.files:
            abort(403, "File uploads are disabled for this demo.")

    @app.after_request
    def prevent_shared_caching(response):
        response.headers["Cache-Control"] = "private, no-store"
        return response
