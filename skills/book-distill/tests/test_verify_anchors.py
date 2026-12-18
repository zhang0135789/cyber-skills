import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.verify_anchors import check_anchor, load_chapters


class VerifyAnchorsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "ch01.txt").write_text(
            "就业率曾经是85%。另一段提到55%，两者并非同一指标。", encoding="utf-8"
        )
        (self.root / "ch02.txt").write_text(
            "2003年，某项比例达到40%。原文上下文保留在这里。", encoding="utf-8"
        )
        self.chapters = load_chapters(str(self.root))

    def tearDown(self):
        self.tmp.cleanup()

    def test_legacy_string_never_auto_passes(self):
        status, _, _ = check_anchor("就业率85%降到55%", "ch01", self.chapters)
        self.assertEqual(status, "review_no_evidence")

    def test_unrelated_numbers_without_exact_evidence_do_not_pass(self):
        anchor = {"claim": "就业率从85%降到55%", "source_chapter": "ch01",
                  "page": "p. 1", "evidence": "就业率从85%降到55%"}
        status, _, _ = check_anchor(anchor, "ch01", self.chapters)
        self.assertEqual(status, "miss")

    def test_exact_evidence_and_locator_pass(self):
        anchor = {"claim": "某项比例达到40%", "source_chapter": "ch02",
                  "page": "p. 2", "paragraph_id": "ch02-p001",
                  "evidence": "2003年，某项比例达到40%。"}
        status, _, _ = check_anchor(anchor, "ch02", self.chapters)
        self.assertEqual(status, "hit")

    def test_claim_number_mismatch_is_review_not_pass(self):
        anchor = {"claim": "某项比例达到32.4%", "source_chapter": "ch02",
                  "page": "p. 2", "evidence": "2003年，某项比例达到40%。"}
        status, _, _ = check_anchor(anchor, "ch02", self.chapters)
        self.assertEqual(status, "review_number_mismatch")

    def test_cross_chapter_is_review_grade(self):
        anchor = {"claim": "某项比例达到40%", "source_chapter": "ch02",
                  "page": "p. 2", "evidence": "2003年，某项比例达到40%。"}
        status, _, _ = check_anchor(anchor, "ch01", self.chapters)
        self.assertEqual(status, "cross")

    def test_missing_source_chapter_is_searched_book_wide(self):
        anchor = {"claim": "某项比例达到40%", "page": "p. 2",
                  "evidence": "2003年，某项比例达到40%。"}
        status, _, meta = check_anchor(anchor, "ch01", self.chapters)
        self.assertEqual(status, "cross")
        self.assertEqual(meta["source_chapter"], "ch02")


    def test_invalid_source_chapter_still_searches_book_wide(self):
        anchor = {"claim": "某项比例达到40%", "source_chapter": "ch99",
                  "page": "p. 2", "evidence": "2003年，某项比例达到40%。"}
        status, _, meta = check_anchor(anchor, "ch01", self.chapters)
        self.assertEqual(status, "cross")
        self.assertEqual(meta["source_chapter"], "ch02")


    def test_empty_manifest_returns_error(self):
        manifest = self.root / "anchors.json"
        manifest.write_text("[]", encoding="utf-8")
        script = Path(__file__).resolve().parents[1] / "scripts" / "verify_anchors.py"
        result = subprocess.run(
            [sys.executable, str(script), "--chapters-dir", str(self.root),
             "--anchors", str(manifest)],
            capture_output=True, text=True, encoding="utf-8"
        )
        self.assertEqual(result.returncode, 3)
        self.assertIn("非空数组", result.stderr)

    def test_chinese_number_requires_human_review(self):
        anchor = {"claim": "比例达到四成", "source_chapter": "ch02",
                  "page": "p. 2", "evidence": "2003年，某项比例达到40%。"}
        status, _, _ = check_anchor(anchor, "ch02", self.chapters)
        self.assertEqual(status, "review_non_arabic_number")


if __name__ == "__main__":
    unittest.main()
