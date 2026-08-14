from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


collect = load("collect_history", ROOT / "evaluation" / "collect_history.py")
evaluate = load("evaluate", ROOT / "evaluation" / "evaluate.py")


class PipelineTests(unittest.TestCase):
    def test_history_parses_both_label_formats_and_latency(self):
        text = """2026-08-12 15:00:00.000 坂本龍馬は薩摩藩へ向かった。
2026-08-12 15:00:00.500 必应 坂本龙马前往萨摩藩。
2026-08-12 15:00:01.250 [Sakura] 坂本龙马前往萨摩藩。
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.txt"
            path.write_text(text, encoding="utf-8")
            rows = collect.parse_history(path)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["bing_latency_ms"], "500.0")
        self.assertEqual(rows[0]["sakura_latency_ms"], "1250.0")

    def test_chrf_is_bounded_and_identity_is_100(self):
        self.assertEqual(evaluate.chrf_pp("大政奉还", "大政奉还"), 100.0)
        self.assertGreaterEqual(evaluate.chrf_pp("倒幕", "佐幕"), 0.0)
        self.assertLessEqual(evaluate.chrf_pp("倒幕", "佐幕"), 100.0)

    def test_percentiles(self):
        self.assertEqual(evaluate.percentile([500, 800], 0.50), 650)
        self.assertEqual(evaluate.percentile([500, 800], 0.95), 785)


if __name__ == "__main__":
    unittest.main()
