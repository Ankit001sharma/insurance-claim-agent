"""The HTTP API for the web app, and (when frontend/dist exists) the web app itself.

    uvicorn backend.api.main:app --reload --port 8000        (docs at http://localhost:8000/docs)

Every /api route except health and login needs an advisor's account (backend/api/auth.py): ADMIN_EMAIL and
ADMIN_PASSWORD make the first admin, SESSION_SECRET signs the sessions. Without them the app refuses to start
unless ALLOW_NO_PASSWORD=1 (local development only).
AGENTS_FAKE=1 uses fake agents (no model calls). ALLOW_SIMULATED_TODAY=1 lets a request set the date
with the X-Simulated-Today header (demos and tests); otherwise the header is ignored.
POSTGRES_URL keeps cases in Postgres instead of SQLite files in data/app/ (backend/core/db.py).
SMTP_* and REMINDER_* settings turn on email reminders before deadlines (backend/notify/).
"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request

from backend import store
from backend.api import auth
from backend.api.routes import (
    advisors,
    cases,
    clients,
    documents,
    overview,
    reminders,
    signin,
)
from backend.core import db
from backend.core.clock import startup_warning, use_today
from backend.core.config import flag
from backend.graph import lifecycle

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
MAX_BODY_BYTES = 32 * 1024 * 1024   # a request body; uploads are 10 MB at most (backend/ingest/uploads.py)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    auth.check_settings()  # refuse to start unprotected; makes the first admin
    if startup_warning():
        print(startup_warning(), flush=True)
    if db.postgres_url():
        lifecycle.graph()  # refuse to start without the database; creates the lifecycle's tables
    store.fail_unfinished("The app restarted before this assessment finished. Please retry.")
    yield
    db.close()


app = FastAPI(title="Insurance claim agent", version="0.25.0", lifespan=lifespan,
              description="Contest a rejected health insurance claim: assessment, deadlines, drafts. "
                          "Nothing is ever sent for you: every draft is approved and sent by the user.")


class SimulatedToday:
    """Runs the request (and any job it queues) on the date in X-Simulated-Today, if allowed."""

    def __init__(self, app_):
        self.app = app_

    async def __call__(self, scope, receive, send):
        value = None
        if scope["type"] == "http" and flag("ALLOW_SIMULATED_TODAY"):
            value = dict(scope.get("headers") or []).get(b"x-simulated-today")
        if not value:
            return await self.app(scope, receive, send)
        try:
            ctx = use_today(value.decode())
            ctx.__enter__()
        except ValueError:
            return await self.app(scope, receive, send)
        try:
            await self.app(scope, receive, send)
        finally:
            ctx.__exit__(None, None, None)


class LimitBodySize:
    """Answers 413 to a request body over MAX_BODY_BYTES, before it is all read into memory: by its
    Content-Length, or while it arrives when it has none."""

    def __init__(self, app_):
        self.app = app_

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        limit = MAX_BODY_BYTES
        length = dict(scope.get("headers") or []).get(b"content-length")
        if length is not None and (not length.isdigit() or int(length) > limit):
            return await self._refuse(scope, receive, send)
        received, started = [0], [False]

        async def counted_receive():
            message = await receive()
            if message["type"] == "http.request":
                received[0] += len(message.get("body", b""))
                if received[0] > limit:      # FastAPI passes an HTTPException through as its response
                    raise HTTPException(413, _too_large())
            return message

        async def tracked_send(message):
            started[0] = started[0] or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, counted_receive, tracked_send)
        except HTTPException as e:
            if e.status_code != 413 or started[0]:
                raise
            await self._refuse(scope, receive, send)

    @staticmethod
    async def _refuse(scope, receive, send):
        await JSONResponse({"detail": _too_large()}, status_code=413)(scope, receive, send)


def _too_large() -> str:
    return f"The request is too large (over {max(MAX_BODY_BYTES // (1024 * 1024), 1)} MB)."


class RequireSignIn:
    """Answers 401 to /api requests without a valid session cookie; otherwise the routes find who is asking
    in request.state.advisor (auth.current_advisor)."""

    def __init__(self, app_):
        self.app = app_

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and auth.needs_sign_in(scope["path"]):
            advisor = await run_in_threadpool(auth.advisor_for, Request(scope).cookies)   # reads the database
            if advisor is None:
                return await JSONResponse({"detail": "Please sign in."}, status_code=401)(scope, receive, send)
            scope.setdefault("state", {})["advisor"] = advisor
        await self.app(scope, receive, send)


def not_found(_request, error: store.NoSuchCase | store.NoSuchClient) -> JSONResponse:
    """A case (or client) that does not exist and another advisor's get the same 404, so numbers cannot be probed."""
    return JSONResponse({"detail": str(error)}, status_code=404)


def serve_frontend(app_: FastAPI, dist: Path) -> None:
    """Serves the built web app: its files, and index.html for any other non-/api path (the app's
    own routes such as /cases/CF-0001). Call after every API route is added."""
    dist = dist.resolve()
    if (dist / "assets").is_dir():
        app_.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app_.get("/{path:path}", include_in_schema=False)
    def web_app(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Not found.")
        file = (dist / path).resolve()
        if path and file.is_file() and file.is_relative_to(dist):
            return FileResponse(file)
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})


app.add_exception_handler(store.NoSuchCase, not_found)
app.add_exception_handler(store.NoSuchClient, not_found)
app.add_middleware(SimulatedToday)
app.add_middleware(RequireSignIn)
app.add_middleware(LimitBodySize)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"],
                   allow_headers=["*"])
app.include_router(signin.router)
app.include_router(advisors.router)
app.include_router(clients.router)
app.include_router(cases.router)
app.include_router(documents.router)
app.include_router(overview.router)
app.include_router(reminders.router)
if (FRONTEND_DIST / "index.html").is_file():
    serve_frontend(app, FRONTEND_DIST)
