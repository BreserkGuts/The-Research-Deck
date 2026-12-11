"""Export FastAPI OpenAPI schema to contracts/openapi.json."""

import json
from pathlib import Path
import sys

API_DIR = Path(__file__).resolve().parents[1] / "apps" / "api"
sys.path.insert(0, str(API_DIR))

from app.main import create_app  # noqa: E402


def main() -> None:
    app = create_app()
    schema = app.openapi()
    target = Path(__file__).resolve().parents[1] / "contracts" / "openapi.json"
    target.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote OpenAPI snapshot to {target}")


if __name__ == "__main__":
    main()
