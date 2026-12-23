"""Check Python, keys, models and data.  Run from the project folder:  python scripts/check_setup.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ok = True
v = sys.version_info
if v < (3, 11):
    print(f"Python {sys.version.split()[0]} -> please install 3.12")
elif v >= (3, 14):
    print(f"Python {sys.version.split()[0]} works, but 3.12 is safer: some packages lag behind new Python releases")
else:
    print(f"Python {sys.version.split()[0]} OK")

try:
    from backend.core.config import settings
    from backend.core.llm import CostTracker, chat
except ImportError as e:
    print("Missing packages. Run: pip install -r requirements.txt", e)
    sys.exit(1)

missing = settings.missing_keys()
if missing:
    print(f"{', '.join(missing)} missing in .env (needed by the models configured there). "
          "Copy .env.example to .env and add your key.")
    sys.exit(1)
print(f"Models: fast={settings.model_fast}  strong={settings.model_strong}  embed={settings.model_embed}  "
      f"fallbacks={list(settings.fallback_models)}")

tiers = ("fast",) if settings.model_fast == settings.model_strong else ("fast", "strong")
for tier in tiers:
    tracker = CostTracker()
    try:
        msg = chat([{"role": "user", "content": "Reply with exactly: ready"}], tier=tier, tracker=tracker,
                   max_tokens=200)
        print(f"{tier} model OK ({tracker.models[-1]}): {(msg.content or '').strip()!r} "
              f"(cost ${tracker.spent_usd:.6f})")
    except Exception as e:  # noqa: BLE001 - report any failure and go on
        ok = False
        print(f"{tier} model FAILED: {e}")

raw = settings.data_dir / "raw"
for folder in ("policies", "regulations", "awards", "heldout"):
    n = len([p for p in (raw / folder).glob("*") if p.is_file() and p.suffix.lower() == ".pdf"])
    print(f"data/raw/{folder}: {n} PDF(s)")
processed = settings.data_dir / "processed"
for name, fix in (("chunks.jsonl", "python scripts/ingest.py"), ("embeddings.json", "python scripts/build_index.py")):
    if not (processed / name).exists():
        ok = False
        print(f"data/processed/{name} missing: run {fix}")

print("\nAll good." if ok else "\nFix the errors above.")
