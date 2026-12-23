"""Work that outlives its test (a queued assessment job, a stray thread) must still find the API blocked
and the test database in use: on 21 Dec a leaked job ran the real team on the owner's data/app database.
The thread below only looks; it calls nothing."""
import os
import threading
import time
from pathlib import Path

import pytest

pytest.importorskip("langgraph")

from backend import store
from backend.core import llm
from backend.graph import lifecycle
from backend.knowledge import embed

REAL_APP_DATA = (Path(__file__).resolve().parents[1] / "data" / "app").resolve()
seen: dict = {}


def _look_after_the_test_ended():
    time.sleep(0.5)          # by now the first test has finished and its fixtures are undone
    seen.update(
        completion_blocked=getattr(llm.completion, "blocks_api", False),
        embedding_blocked=getattr(embed.embedding, "blocks_api", False),
        store_db=Path(store.DB_PATH).resolve(), lifecycle_db=Path(lifecycle.DB_PATH).resolve(),
        postgres_url=os.getenv("POSTGRES_URL"))


def test_1_leave_a_thread_running():
    threading.Thread(target=_look_after_the_test_ended, daemon=True).start()


def test_2_what_the_leftover_thread_could_reach():
    for _ in range(50):
        if seen:
            break
        time.sleep(0.05)
    assert seen, "the thread did not report"
    assert seen["completion_blocked"] and seen["embedding_blocked"]
    for db in (seen["store_db"], seen["lifecycle_db"]):
        assert not db.is_relative_to(REAL_APP_DATA), db
    assert seen["postgres_url"] is None


def test_the_api_is_blocked_outside_any_fixture():
    """Not only inside a test: the module attributes themselves are the blocker."""
    assert getattr(llm.completion, "blocks_api", False)
    with pytest.MonkeyPatch.context() as m:
        m.setattr(llm, "completion", lambda **k: "a test's own fake")
    assert getattr(llm.completion, "blocks_api", False)      # undoing a fake restores the block
