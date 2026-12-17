import pytest

import backend.core.config  # noqa: F401 - loads .env now, so the fixture below has the last word


@pytest.fixture(autouse=True)
def never_the_real_database(monkeypatch):
    """Tests must not touch the cases in a POSTGRES_URL from .env. test_storage.py sets its own."""
    monkeypatch.delenv("POSTGRES_URL", raising=False)
