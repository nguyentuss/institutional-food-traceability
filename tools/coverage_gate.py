"""Apply one limit for lines and one limit for branches to a `coverage.json` report.

Usage: python tools/coverage_gate.py --lines 90 --branches 80 [--report coverage.json]
Exit code 0 means that both limits pass. Exit code 1 means that one limit fails.
"""

import argparse
import json
import sys
from pathlib import Path


def percent(covered: int, total: int) -> float:
    return 100.0 if total == 0 else 100.0 * covered / total


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", default="coverage.json", help="Path of the JSON report.")
    parser.add_argument("--lines", type=float, required=True, help="Least percent of lines.")
    parser.add_argument("--branches", type=float, required=True, help="Least percent of branches.")
    args = parser.parse_args(argv)

    totals = json.loads(Path(args.report).read_text())["totals"]
    if "num_branches" not in totals:
        print("The report has no branch data. Turn on `branch = true` in the coverage run.")
        return 1
    measured = {
        "lines": percent(totals["covered_lines"], totals["num_statements"]),
        "branches": percent(totals["covered_branches"], totals["num_branches"]),
    }
    limits = {"lines": args.lines, "branches": args.branches}
    failed = False
    for name, value in measured.items():
        verdict = "ok" if value >= limits[name] else "FAIL"
        failed = failed or verdict == "FAIL"
        print(f"{name}: {value:.2f}% (limit {limits[name]:.2f}%) {verdict}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
