"""Postgres, when POSTGRES_URL is set: one small connection pool shared by the app's records
(backend/store.py) and the case lifecycle (backend/graph/lifecycle.py). Without it, both use SQLite
files in data/app/ and nothing here runs.

    POSTGRES_URL=postgresql://USER:PASSWORD@HOST:5432/claims
    Cloud SQL from Cloud Run: postgresql://USER:PASSWORD@/claims?host=/cloudsql/PROJECT:REGION:INSTANCE

The URL holds a password: never log it (where() is safe to show).
"""
import os
import threading

MAX_CONNECTIONS = 5          # the smallest Cloud SQL machine allows about 25 in total
START_TIMEOUT_SECONDS = 30
_pools: dict = {}
_lock = threading.Lock()


def postgres_url() -> str:
    """Read when asked, so tests can change it. Empty means SQLite."""
    return os.getenv("POSTGRES_URL", "").strip()


def where() -> str:
    """The database's address without the password, for messages."""
    from psycopg.conninfo import conninfo_to_dict
    try:
        parts = conninfo_to_dict(postgres_url())
    except Exception:  # noqa: BLE001 - the parser's message can repeat the URL, password included
        return "an address that cannot be read (check POSTGRES_URL)"
    return f"{parts.get('host', 'localhost')} / {parts.get('dbname', '?')}"


def pool():
    """The pool for the current POSTGRES_URL, opened on first use. Raises RuntimeError if unreachable."""
    url = postgres_url()
    with _lock:
        if url not in _pools:
            from psycopg.rows import dict_row
            from psycopg_pool import ConnectionPool
            # autocommit, dict rows and no prepared statements: what LangGraph's PostgresSaver needs.
            # check: a connection the server closed while the app was idle is replaced, not used.
            new = ConnectionPool(url, min_size=1, max_size=MAX_CONNECTIONS, open=False,
                                 check=ConnectionPool.check_connection,
                                 kwargs={"autocommit": True, "row_factory": dict_row, "prepare_threshold": None})
            try:
                new.open(wait=True, timeout=START_TIMEOUT_SECONDS)
            except Exception as e:  # noqa: BLE001 - any connect failure becomes one plain error
                new.close()
                raise RuntimeError(f"Cannot connect to Postgres at {where()}: {type(e).__name__}") from None
            _pools[url] = new
        return _pools[url]


def close() -> None:
    """Close every pool (app shutdown, tests)."""
    with _lock:
        for p in _pools.values():
            p.close()
        _pools.clear()
