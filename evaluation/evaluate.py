#!/usr/bin/env python3
"""Evaluate the 300-sentence Ishin Japanese-to-Chinese translation sample."""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
import sys
from collections import Counter
from pathlib import Path


ENGINES = ("bing", "sakura")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def normalize(text: str) -> str:
    return re.sub(r"\s+", "", (text or "").strip())


def ngrams(text: str, n: int) -> Counter[str]:
    return Counter(text[i : i + n] for i in range(max(0, len(text) - n + 1)))


def chrf_pp(hypothesis: str, reference: str, beta: float = 2.0) -> float:
    """Dependency-free sentence chrF++ approximation (character 1-6 + word 1-2)."""
    hyp = normalize(hypothesis)
    ref = normalize(reference)
    if not hyp or not ref:
        return 0.0
    scores: list[float] = []
    for n in range(1, 7):
        hc, rc = ngrams(hyp, n), ngrams(ref, n)
        if not hc and not rc:
            continue
        overlap = sum((hc & rc).values())
        precision = overlap / max(1, sum(hc.values()))
        recall = overlap / max(1, sum(rc.values()))
        denom = beta * beta * precision + recall
        scores.append((1 + beta * beta) * precision * recall / denom if denom else 0.0)
    # Chinese has no explicit word boundaries. Add punctuation-delimited segments as
    # the two word-order components required by chrF++.
    hyp_words = [x for x in re.split(r"[，。！？；、,.!?;]+", hypothesis) if normalize(x)]
    ref_words = [x for x in re.split(r"[，。！？；、,.!?;]+", reference) if normalize(x)]
    for n in (1, 2):
        hc = Counter(tuple(hyp_words[i : i + n]) for i in range(max(0, len(hyp_words) - n + 1)))
        rc = Counter(tuple(ref_words[i : i + n]) for i in range(max(0, len(ref_words) - n + 1)))
        if not hc and not rc:
            continue
        overlap = sum((hc & rc).values())
        precision = overlap / max(1, sum(hc.values()))
        recall = overlap / max(1, sum(rc.values()))
        denom = beta * beta * precision + recall
        scores.append((1 + beta * beta) * precision * recall / denom if denom else 0.0)
    return 100.0 * statistics.fmean(scores)


def percentile(values: list[float], percentile_value: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = (len(ordered) - 1) * percentile_value
    lower, upper = math.floor(rank), math.ceil(rank)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (rank - lower)


def glossary_score(rows: list[dict[str, str]], glossary: list[dict[str, str]], engine: str) -> dict:
    expected = correct = 0
    failures: list[dict[str, str]] = []
    for row in rows:
        source, output = row.get("source", ""), row.get(engine, "")
        for term in glossary:
            if term["source"] and term["source"] in source:
                expected += 1
                if term["target"] in output:
                    correct += 1
                else:
                    failures.append({"id": row.get("id", ""), "source_term": term["source"], "expected": term["target"]})
    return {
        "correct": correct,
        "expected": expected,
        "accuracy": round(100.0 * correct / expected, 3) if expected else None,
        "failures": failures[:30],
    }


def optional_comet(sources: list[str], hypotheses: list[str], references: list[str], model_name: str) -> dict:
    try:
        from comet import download_model, load_from_checkpoint  # type: ignore
    except ImportError:
        return {"status": "not_computed", "reason": "Install unbabel-comet in a separate Python 3.10 environment."}
    checkpoint = download_model(model_name)
    model = load_from_checkpoint(checkpoint)
    data = [{"src": s, "mt": h, "ref": r} for s, h, r in zip(sources, hypotheses, references)]
    prediction = model.predict(data, batch_size=8, gpus=1)
    return {"status": "computed", "model": model_name, "score": float(prediction.system_score)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=Path, required=True)
    parser.add_argument("--glossary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--with-comet", action="store_true")
    parser.add_argument("--comet-model", default="Unbabel/wmt22-comet-da")
    args = parser.parse_args()

    rows = read_csv(args.samples)
    glossary = read_csv(args.glossary)
    sourced = [row for row in rows if normalize(row.get("source", ""))]
    referenced = [row for row in sourced if normalize(row.get("reference", ""))]
    report: dict = {
        "sample_target": 300,
        "source_collected": len(sourced),
        "reference_completed": len(referenced),
        "ready_for_final_report": len(sourced) >= 300 and len(referenced) >= 300,
        "engines": {},
        "notes": [
            "PPL is intentionally excluded because it measures target fluency, not translation fidelity.",
            "COMET is only meaningful after independent human references are complete.",
        ],
    }
    for engine in ENGINES:
        translated = [row for row in sourced if normalize(row.get(engine, ""))]
        missing = len(sourced) - len(translated)
        latency_values = []
        for row in translated:
            try:
                latency_values.append(float(row.get(f"{engine}_latency_ms", "")))
            except (TypeError, ValueError):
                pass
        engine_refs = [row for row in referenced if normalize(row.get(engine, ""))]
        scores = [chrf_pp(row[engine], row["reference"]) for row in engine_refs]
        item = {
            "translated": len(translated),
            "missing": missing,
            "omission_rate": round(100.0 * missing / len(sourced), 3) if sourced else None,
            "chrf_pp": round(statistics.fmean(scores), 3) if scores else None,
            "glossary": glossary_score(sourced, glossary, engine),
            "latency_ms": {
                "count": len(latency_values),
                "p50": percentile(latency_values, 0.50),
                "p95": percentile(latency_values, 0.95),
                "p99": percentile(latency_values, 0.99),
            },
            "comet": {"status": "not_computed", "reason": "Pass --with-comet after all references are human-reviewed."},
        }
        if args.with_comet and engine_refs:
            item["comet"] = optional_comet(
                [row["source"] for row in engine_refs],
                [row[engine] for row in engine_refs],
                [row["reference"] for row in engine_refs],
                args.comet_model,
            )
        report["engines"][engine] = item

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
