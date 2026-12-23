""".env.example lists every setting the code reads, with the code's defaults (audit A3, A4), and the local
Postgres container is reachable from this computer only (D4). Reads files; runs nothing."""
import re
from pathlib import Path

from backend.core import llm

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = (ROOT / ".env.example").read_text(encoding="utf-8")
SET_BY_THE_PLATFORM = {"K_SERVICE", "PORT"}       # Cloud Run sets these; nobody writes them in .env


def _settings_read_by_code() -> set[str]:
    pattern = re.compile(r"""(?:getenv|environ\.get|environ\[|flag)\(?\s*["']([A-Z][A-Z0-9_]+)["']""")
    names = set()
    for folder in ("backend", "scripts", "evals"):
        for path in (ROOT / folder).rglob("*.py"):
            names |= set(pattern.findall(path.read_text(encoding="utf-8")))
    return names - SET_BY_THE_PLATFORM


def test_every_setting_the_code_reads_is_in_env_example():
    listed = set(re.findall(r"^#?\s*([A-Z][A-Z0-9_]+)=", EXAMPLE, re.MULTILINE))
    assert not _settings_read_by_code() - listed, sorted(_settings_read_by_code() - listed)


def test_env_example_pacing_matches_the_code_default():
    value = re.search(r"^LLM_MIN_INTERVAL_SECONDS=(\S+)", EXAMPLE, re.MULTILINE).group(1)
    assert float(value) == llm.MIN_INTERVAL_DEFAULT


def test_local_postgres_listens_on_this_computer_only():
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    ports = re.findall(r"^\s*-\s*\"?([^\"\s#]+:5432)\"?", compose, re.MULTILINE)
    assert ports and all(p.startswith("127.0.0.1:") for p in ports), ports
