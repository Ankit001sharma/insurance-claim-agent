"""Every scenario in data/scenarios replays with fake agents and meets its expectations (no API calls)."""
from pathlib import Path

import pytest

pytest.importorskip("langgraph")

from scripts import replay

SCENARIOS = sorted((Path(__file__).resolve().parents[1] / "data" / "scenarios").glob("*.json"))


@pytest.fixture(autouse=True)
def no_real_model(monkeypatch):
    monkeypatch.setenv("TRACING", "off")

    def refuse(*args, **kwargs):
        raise AssertionError("a scenario replay tried to call the real model")
    monkeypatch.setattr("backend.core.llm.completion", refuse)     # the one place a model is called


def test_there_are_four_scenarios():
    assert len(SCENARIOS) >= 4


@pytest.mark.parametrize("path", SCENARIOS, ids=lambda p: p.stem)
def test_scenario(path):
    assert replay.run(path, out=lambda *a: None) == []
