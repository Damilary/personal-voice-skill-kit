"""Tests for the configurable anti-AI draft linter and utility helpers."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from voice_skill_kit import (  # noqa: E402
    audit_plain_words,
    lint_draft,
    load_voice_config,
    split_casual_text,
)


class TestVoiceLinter(unittest.TestCase):
    def setUp(self) -> None:
        cfg_path = ROOT / "examples" / "fictional-founder-voice" / "voice-config.json"
        self.cfg = load_voice_config(cfg_path)
        self.samples = ROOT / "examples" / "fictional-founder-voice" / "sample-drafts"

    def test_all_passing_sample_drafts(self) -> None:
        expected = {
            "casual": "pass-casual.txt",
            "boundary": "pass-boundary.txt",
            "executive": "pass-executive.txt",
            "builder": "pass-builder.txt",
        }
        for mode, filename in expected.items():
            text = (self.samples / filename).read_text(encoding="utf-8")
            result = lint_draft(text, mode=mode, config=self.cfg)
            self.assertEqual(result["status"], "PASS", f"{filename} failed: {result}")

    def test_ai_slop_sample_fails_expected_rules(self) -> None:
        text = (self.samples / "fail-ai-slop.txt").read_text(encoding="utf-8")
        result = lint_draft(text, mode="executive", channel="chat", config=self.cfg)
        self.assertEqual(result["status"], "FAIL")
        rules = {err["rule"] for err in result["errors"]}
        self.assertTrue(
            {
                "AI_CLICHE_MOMENT",
                "AI_CLICHE_ESTABLISH",
                "AI_CLICHE_EOD",
                "AI_CLICHE_DELVE",
                "AI_FILLER_BANNED",
                "STIFF_CASUAL_OPENER",
                "BRAND_ISOLATION_FIREWALL",
            }.issubset(rules),
            f"Unexpected rule set: {rules}",
        )

    def test_dashes_emojis_redlines_and_pressure_leaks(self) -> None:
        em_draft = "Quick update \u2014 call me later \u2013 thanks."
        res_dash = lint_draft(em_draft, mode="casual", config=self.cfg)
        dash_rules = {e["rule"] for e in res_dash["errors"]}
        self.assertIn("EM_DASH_BANNED", dash_rules)
        self.assertIn("EN_DASH_BANNED", dash_rules)

        allowed_dash = lint_draft(em_draft, mode="casual", config=self.cfg, allow_emdash=True)
        self.assertEqual(allowed_dash["status"], "PASS")

        emoji_draft = "Ship it now \U0001F680\U0001F680"
        res_builder = lint_draft(emoji_draft, mode="builder", config=self.cfg)
        self.assertEqual(res_builder["status"], "FAIL")
        self.assertIn("MODE_EMOJI_CAP", {e["rule"] for e in res_builder["errors"]})
        self.assertIn("REPEATED_EMOJI", {w["rule"] for w in res_builder["warnings"]})

        redline_draft = "We can guarantee 100% returns this quarter."
        res_red = lint_draft(redline_draft, mode="executive", config=self.cfg)
        self.assertIn("HARD_REDLINE_1", {e["rule"] for e in res_red["errors"]})

        weak_draft = "After everything I've done for you, please just tell me what I did wrong."
        res_weak = lint_draft(weak_draft, mode="boundary", config=self.cfg)
        self.assertIn("WEAK_PHRASING", {e["rule"] for e in res_weak["errors"]})

        leak_draft = "Here is my lowest price because I need money urgently."
        res_leak = lint_draft(leak_draft, mode="executive", config=self.cfg)
        self.assertIn("PRESSURE_LEAK", {e["rule"] for e in res_leak["errors"]})

    def test_casual_text_splitter_and_plain_words(self) -> None:
        long_text = (
            "First update is ready for final review, second milestone moves to Friday afternoon, "
            "third checklist item is already cleared, and the summary sheet is clean. Call when free."
        )
        bubbles = split_casual_text(long_text, max_words_per_bubble=12)
        self.assertGreaterEqual(len(bubbles), 3)
        self.assertEqual(bubbles[-1], "Call when free.")

        findings = audit_plain_words("We should utilize this tool in order to facilitate rollout.")
        rules = {f["rule"] for f in findings}
        self.assertEqual(rules, {"UTILIZE", "IN_ORDER_TO", "FACILITATE"})


if __name__ == "__main__":
    unittest.main()
