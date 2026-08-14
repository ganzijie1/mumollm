#!/usr/bin/env python3
"""Merge LunaTranslator timestamped history into the 300-row evaluation CSV."""

from __future__ import annotations

import argparse
import csv
import re
from datetime import datetime
from pathlib import Path


LINE = re.compile(r"^(?P<time>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})(?:\.(?P<ms>\d{1,3}))?\s+(?P<text>.*)$")
ENGINE = re.compile(r"^\[(?P<label>[^]]+)]\s*(?P<text>.*)$")


def parse_time(match: re.Match[str]) -> datetime:
    value = datetime.strptime(match.group("time"), "%Y-%m-%d %H:%M:%S")
    return value.replace(microsecond=int((match.group("ms") or "0").ljust(3, "0")) * 1000)


def engine_name(label: str) -> str | None:
    lowered = label.lower()
    if "sakura" in lowered or "特定离线" in label:
        return "sakura"
    if "bing" in lowered or "必应" in label:
        return "bing"
    return None


def split_engine_line(text: str) -> tuple[str | None, str]:
    bracketed = ENGINE.match(text)
    if bracketed:
        return engine_name(bracketed.group("label")), bracketed.group("text").strip()
    for label in ("特定离线翻译模型", "Sakura", "sakura", "必应", "Bing", "bing"):
        prefix = label + " "
        if text.startswith(prefix):
            return engine_name(label), text[len(prefix) :].strip()
    return None, text


def parse_history(path: Path) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    source_time: datetime | None = None
    for raw in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = raw.strip()
        if not line:
            continue
        time_match = LINE.match(line)
        if not time_match:
            continue
        timestamp, text = parse_time(time_match), time_match.group("text").strip()
        label_engine, translated_text = split_engine_line(text)
        if not label_engine:
            if current and current.get("source"):
                records.append(current)
            current = {"source": text, "source_time": timestamp.isoformat(timespec="milliseconds")}
            source_time = timestamp
            continue
        if current is None:
            continue
        current[label_engine] = translated_text
        current[f"{label_engine}_time"] = timestamp.isoformat(timespec="milliseconds")
        if source_time:
            current[f"{label_engine}_latency_ms"] = str(round((timestamp - source_time).total_seconds() * 1000, 3))
    if current and current.get("source"):
        records.append(current)
    return records


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--history-dir", type=Path, required=True)
    parser.add_argument("--samples", type=Path, required=True)
    args = parser.parse_args()
    fields = ["id", "source", "bing", "sakura", "reference", "source_time", "bing_time", "sakura_time", "bing_latency_ms", "sakura_latency_ms", "hook_expected", "category", "notes"]
    existing: list[dict[str, str]] = []
    if args.samples.exists():
        with args.samples.open("r", encoding="utf-8-sig", newline="") as handle:
            existing = list(csv.DictReader(handle))
    by_source = {row.get("source", "").strip(): row for row in existing if row.get("source", "").strip()}
    additions: list[dict[str, str]] = []
    for path in sorted(args.history_dir.glob("*.txt")):
        for record in parse_history(path):
            source = record["source"].strip()
            if source in by_source:
                by_source[source].update({k: v for k, v in record.items() if v})
            else:
                additions.append(record)
                by_source[source] = record
    filled = [row for row in existing if row.get("source", "").strip()]
    filled.extend(additions)
    filled = filled[:300]
    output: list[dict[str, str]] = []
    for index in range(300):
        row = filled[index] if index < len(filled) else {}
        row["id"] = str(index + 1)
        row.setdefault("hook_expected", "1")
        output.append({field: row.get(field, "") for field in fields})
    with args.samples.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(output)
    print(f"Collected {len(filled)}/300 unique source lines into {args.samples}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
