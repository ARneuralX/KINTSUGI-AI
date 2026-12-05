"""Generate a checked-in OpenAPI document from the live FastAPI app."""
import json
from pathlib import Path

from kintsugi.main import app


def main() -> None:
    """Write sorted OpenAPI JSON next to the backend package."""
    target = Path(__file__).resolve().parent.parent / "openapi.json"
    target.write_text(json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
