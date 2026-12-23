"""Make the frontend's API types (frontend/src/api/schema.d.ts) from the backend code. No server needed.

    python scripts/api_types.py            # write the file (after changing backend/api/schemas.py or a route)
    python scripts/api_types.py --check    # fail if the committed file is out of date (CI runs this)

Needs Node (npx). The generator's version is pinned, so the same code always gives the same file.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "frontend" / "src" / "api" / "schema.d.ts"
GENERATOR = "openapi-typescript@7.13.0"


def generate(target: Path) -> None:
    from backend.api.main import app
    npx = shutil.which("npx")
    if npx is None:
        raise SystemExit("npx not found: install Node.js")
    with tempfile.TemporaryDirectory() as tmp:
        spec = Path(tmp) / "openapi.json"
        spec.write_text(json.dumps(app.openapi()), encoding="utf-8")
        subprocess.run([npx, "--yes", GENERATOR, str(spec), "-o", str(target)], check=True,
                       stdout=subprocess.DEVNULL)


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")     # Windows checkouts use CRLF


def main() -> int:
    if "--check" not in sys.argv[1:]:
        generate(OUT)
        print(f"Wrote {OUT.relative_to(ROOT)}")
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        fresh = Path(tmp) / "schema.d.ts"
        generate(fresh)
        if _text(fresh) == _text(OUT):
            print(f"{OUT.relative_to(ROOT)} matches the backend.")
            return 0
    print(f"{OUT.relative_to(ROOT)} is out of date: run  python scripts/api_types.py  and commit the file.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
