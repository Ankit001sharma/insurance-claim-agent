"""Test safety, for the whole session (not only while a test runs: a queued assessment job or a stray thread
can outlive its test, and on 21 Dec one ran the real team on the owner's data/app database):
- the model and embedding APIs raise NoApiInTests; Langfuse tracing is off;
- the app's SQLite files and the lifecycle's checkpoints are in a temporary folder; POSTGRES_URL is removed;
- after each test, queued assessment jobs finish before the test's fixtures are undone;
- at the end, the run fails if anything in data/app changed.
Tests marked `live` get the real APIs back and run only with RUN_LIVE_API=1."""
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

import backend.core.config  # noqa: F401 - loads .env now, so what is set below has the last word

REAL_APP_DATA = Path(__file__).resolve().parents[1] / "data" / "app"


class NoApiInTests(RuntimeError):
    """A test reached a model or the embedding API. Give the agent a fake (chat_fn=...) instead."""


def _blocked(*args, **kwargs):
    raise NoApiInTests("tests must not call the model or embedding API: pass a fake")


_blocked.blocks_api = True
_REAL: dict = {}                     # (module, name) -> the real function, for `live` tests
_SESSION: dict = {}


def _snapshot(folder: Path) -> dict:
    return {p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in folder.glob("*")} if folder.is_dir() else {}


def pytest_configure(config):
    os.environ.pop("POSTGRES_URL", None)
    os.environ["TRACING"] = "off"
    import litellm

    from backend import store
    from backend.core import llm, tracing
    from backend.graph import lifecycle
    from backend.knowledge import embed
    for module, name in ((litellm, "completion"), (llm, "completion"), (litellm, "embedding"), (embed, "embedding")):
        _REAL[(module, name)] = getattr(module, name)
        setattr(module, name, _blocked)
    tracing._tried[0], tracing._client = True, None          # decided: no Langfuse client
    tmp = Path(tempfile.mkdtemp(prefix="claim-tests-"))
    store.DB_PATH = tmp / "app.sqlite"
    lifecycle.DB_PATH = tmp / "cases.sqlite"
    _SESSION.update(tmp=tmp, app_data=_snapshot(REAL_APP_DATA))


def pytest_unconfigure(config):
    if _SESSION.get("tmp"):
        shutil.rmtree(_SESSION["tmp"], ignore_errors=True)


def pytest_sessionfinish(session, exitstatus):
    if "app_data" in _SESSION and _snapshot(REAL_APP_DATA) != _SESSION["app_data"]:
        session.exitstatus = 1
        print("\nERROR: the tests changed data/app (the owner's cases). Find the test that reached it.",
              file=sys.stderr)


@pytest.fixture(autouse=True)
def never_the_owners_admin(monkeypatch):
    """No admin account from the ADMIN_* settings in .env. Tests that need accounts make their own."""
    monkeypatch.delenv("ADMIN_EMAIL", raising=False)
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)


@pytest.fixture(autouse=True)
def never_the_real_database(monkeypatch):
    """Tests must not touch the cases in a POSTGRES_URL from .env. test_storage.py sets its own."""
    monkeypatch.delenv("POSTGRES_URL", raising=False)


@pytest.fixture(autouse=True)
def never_the_real_api(request, monkeypatch):
    """Tracing off within each test as well; `live` tests get the real APIs back."""
    monkeypatch.setenv("TRACING", "off")
    if request.node.get_closest_marker("live"):
        for (module, name), real in _REAL.items():
            monkeypatch.setattr(module, name, real)


@pytest.fixture(autouse=True)
def finish_queued_jobs():
    """A case created in a test queues an assessment; it must finish while the test's fakes are still in place."""
    yield
    jobs = sys.modules.get("backend.api.jobs")
    if jobs is not None:
        jobs._pool.submit(lambda: None).result(timeout=120)   # one worker: runs after every queued job


def pytest_collection_modifyitems(config, items):
    """Tests marked `live` call the real API; they run only with RUN_LIVE_API=1."""
    if os.getenv("RUN_LIVE_API") == "1":
        return
    skip = pytest.mark.skip(reason="calls the real API: set RUN_LIVE_API=1 to run it")
    for item in items:
        if item.get_closest_marker("live"):
            item.add_marker(skip)


# ---------- the search index (data/processed is git-ignored, so a fresh clone has none) ----------
def _index_missing() -> list[str]:
    from backend.knowledge.search import CHUNKS_FILE, EMBED_FILE
    return [f.name for f in (CHUNKS_FILE, EMBED_FILE) if not f.exists()]


def pytest_sessionstart(session):
    """In CI a missing index is an error: otherwise the tests that need it skip and the run looks green."""
    missing = _index_missing()
    if missing and os.getenv("CI"):
        pytest.exit(f"data/processed/{', '.join(missing)} missing: run python scripts/ingest.py "
                    "and python scripts/build_index.py before the tests", returncode=1)


def pytest_terminal_summary(terminalreporter):
    missing = _index_missing()
    skipped = len(terminalreporter.stats.get("skipped", []))
    if missing and skipped:
        terminalreporter.write_line(
            f"NOTE: data/processed/{', '.join(missing)} not built, so the tests that need it were skipped "
            "(run python scripts/ingest.py, then python scripts/build_index.py).", yellow=True)
