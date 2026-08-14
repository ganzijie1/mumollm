#!/usr/bin/env python3
"""Create an empty, versioned 300-row annotation sheet."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


FIELDS = [
    "id", "source", "bing", "sakura", "reference", "source_time",
    "bing_time", "sakura_time", "bing_latency_ms", "sakura_latency_ms",
    "hook_expected", "category", "notes",
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.output.exists() and not args.force:
        raise SystemExit(f"Refusing to overwrite {args.output}; pass --force to replace it")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        for index in range(1, 301):
            writer.writerow({"id": index, "hook_expected": 1})
    print(f"Created {args.output} with 300 rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
