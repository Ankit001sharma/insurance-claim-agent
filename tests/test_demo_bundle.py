"""The public /demo sample (frontend/src/demo/demo.json) is up to date with the API and fit to publish.
Runs scripts/make_demo_case.py --check in its own process: the script swaps in fake agents and a temporary
store for its whole run, which must not leak into other tests. No model calls, nothing in data/app."""
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("langgraph")

ROOT = Path(__file__).resolve().parents[1]


def test_demo_bundle_is_up_to_date_and_synthetic():
    run = subprocess.run([sys.executable, "scripts/make_demo_case.py", "--check"], check=False, cwd=ROOT,
                         capture_output=True, text=True, timeout=300)
    assert run.returncode == 0, run.stdout + run.stderr


def test_personal_details_check_catches_each_kind():
    sys.path.insert(0, str(ROOT / "scripts"))
    from make_demo_case import PERSONAL
    samples = {"email address": "write to a.b@example.com", "phone number": "call 98765 43210",
               "Aadhaar number": "Aadhaar 1234 5678 9012", "PAN": "PAN ABCDE1234F"}
    for what, text in samples.items():
        assert PERSONAL[what].search(text), what
    assert not any(p.search("Claim No. NGI/HL/2025/00417, amount Rs 48,500") for p in PERSONAL.values())
