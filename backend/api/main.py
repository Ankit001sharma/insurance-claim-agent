"""The HTTP API for the web app.

    uvicorn backend.api.main:app --reload --port 8000        (docs at http://localhost:8000/docs)

AGENTS_FAKE=1 uses fake agents (no model calls). ALLOW_SIMULATED_TODAY=1 lets a request set the date
with the X-Simulated-Today header (demos and tests); otherwise the header is ignored.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes import cases, overview
from backend.core.clock import use_today
from backend.core.config import flag

app = FastAPI(title="Insurance claim agent", version="0.21.0",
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


app.add_middleware(SimulatedToday)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"],
                   allow_headers=["*"])
app.include_router(cases.router)
app.include_router(overview.router)
