"""Load sample conversations into the local SQLite database."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.app import create_app


def main() -> None:
    sample = ROOT / "sample_data" / "conversations.json"
    if not sample.exists():
        from scripts.generate_sample_data import main as gen

        gen()
    items = json.loads(sample.read_text(encoding="utf-8"))
    app = create_app()
    with app.test_client() as client:
        payload = {
            "conversations": [
                {
                    "conversation_id": row["conversation_id"],
                    "timestamp": row["timestamp"],
                    "transcript": row["transcript"],
                    "source": "sample",
                }
                for row in items
            ]
        }
        res = client.post("/api/audit/batch", json=payload)
        print(res.get_json())


if __name__ == "__main__":
    main()
