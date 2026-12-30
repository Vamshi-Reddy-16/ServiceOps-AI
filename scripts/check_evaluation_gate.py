#!/usr/bin/env python
"""Fail CI only on deterministic regressions."""

import json
import sys
from pathlib import Path

report = json.loads(Path("docs/evidence/milestone11-evaluation.json").read_text())
thresholds = {"extraction": 0.95, "intent": 1.0, "rag_grounding": 0.75, "escalation": 1.0}
failed = []
for suite, minimum in thresholds.items():
    metric = report["metrics"].get(suite, {})
    if metric.get("status") != "measured" or metric.get("accuracy", -1) < minimum:
        failed.append(f"{suite}: {metric.get('accuracy', 'unavailable')} < {minimum}")
if failed:
    print("evaluation gate failed")
    print("\n".join(failed))
    sys.exit(1)
print("deterministic evaluation gate passed; provider-dependent checks remain opt-in")
