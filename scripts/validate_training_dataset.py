"""Validate the ten deterministic structured-extraction examples."""

import json
from pathlib import Path

from serviceops_api.workflow.detail import DetailExtraction

DATASET = Path(__file__).parents[1] / "data" / "training" / "detail_examples.jsonl"


def main() -> None:
    rows = [json.loads(line) for line in DATASET.read_text().splitlines() if line.strip()]
    if len(rows) != 10:
        raise SystemExit(f"expected exactly 10 examples, found {len(rows)}")
    for row in rows:
        DetailExtraction.model_validate(row["expected"])
    print(f"validated {len(rows)} structured examples")


if __name__ == "__main__":
    main()
