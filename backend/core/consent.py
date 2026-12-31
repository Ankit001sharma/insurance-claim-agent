"""The consent sentence an advisor ticks before a client's papers are uploaded or a case is made.

Each case keeps who ticked it, when, and the exact sentence (record() below, stored on the case). To change the
wording, ADD a version and point CURRENT at it: never edit an old one, because cases already carry it.
"""
from datetime import UTC, datetime

VERSIONS = {
    "1": {"effective_date": "2026-12-31",
          "sentence": "My client has agreed to share these papers with Claim Fighter for this complaint."},
}
CURRENT = "1"


def current() -> dict:
    return {"version": CURRENT, **VERSIONS[CURRENT]}


def check(version: str | None) -> None:
    """ValueError unless the current sentence was ticked."""
    if not version:
        raise ValueError("Tick the client's consent first: " + VERSIONS[CURRENT]["sentence"])
    if version != CURRENT:
        raise ValueError("The consent sentence has changed. Reload the page, read it again and tick it.")


def record(advisor: dict, version: str | None) -> dict:
    """What the case keeps. The time is the real time, never a simulated date. ValueError as in check()."""
    check(version)
    return {"advisor_id": advisor["id"], "advisor_name": advisor["name"], "version": version,
            "sentence": VERSIONS[version]["sentence"], "at": datetime.now(UTC).isoformat(timespec="seconds")}
