#!/usr/bin/env python
"""Run the deterministic Milestone 11 gate; live evaluation is opt-in."""

import argparse

from serviceops_api.evaluation import DEFAULT_OUTPUT, run_deterministic_evaluation, write_report

parser = argparse.ArgumentParser()
parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
args = parser.parse_args()
report = run_deterministic_evaluation()
path = write_report(report, args.output)
print(f"wrote {path} and {path.with_suffix('.csv')}")
for suite, metric in report["metrics"].items():
    print(f"{suite}: {metric['passed']}/{metric['cases']} ({metric['accuracy']:.4f})")
