"""Run from the project folder:  python scripts/check_setup.py"""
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
except ImportError as e:
    print("Missing packages. Run: pip install -r requirements.txt", e)
    sys.exit(1)

missing = settings.missing_keys()
if missing:
    print(f"{', '.join(missing)} missing in .env (needed by the models configured there). "
          "Copy .env.example to .env and add your key.")
    sys.exit(1)
print(f"Models: fast={settings.model_fast}  strong={settings.model_strong}  embed={settings.model_embed}  fallbacks={list(settings.fallback_models)}")
import litellm
litellm.suppress_debug_info = True

from backend.core.llm import complete

for tier in ("fast", "strong"):
    try:
        text, cost = complete("Reply with exactly: ready", tier=tier, max_tokens=200)
        print(f"{tier} model OK: {text.strip()!r} (cost ${cost:.6f})")
    except Exception as e:
        ok = False
        print(f"{tier} model FAILED: {e}")

raw = settings.data_dir / "raw"
for folder in ("policies", "regulations", "awards"):
    n = len([p for p in (raw / folder).glob("*") if p.name != ".gitkeep"])
    print(f"data/raw/{folder}: {n} file(s)")

print("\nAll good." if ok else "\nFix the errors above.")
