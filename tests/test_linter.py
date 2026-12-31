"""Tests for the configurable anti-AI draft linter and utility helpers."""

from __future__ import annotations

import copy
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if os.environ.get("VOICE_KIT_TEST_SRC") == "1":
    sys.path.insert(0, str(ROOT / "src"))

from voice_skill_kit import (  # noqa: E402
    DEFAULT_CONFIG,
    audit_plain_words,
    lint_draft,
    load_voice_config,
    split_casual_text,
)


class TestVoiceLinter(unittest.TestCase):
    def setUp(self) -> None:
        config_path = ROOT / "examples" / "fictional-founder-voice" / "voice-config.json"
        self.config = load_voice_config(config_path)
        self.samples = ROOT / "examples" / "fictional-founder-voice" / "sample-drafts"

    def test_all_passing_sample_drafts(self) -> None:
        expected = {
            "casual": "pass-casual.txt",
            "boundary": "pass-boundary.txt",
            "executive": "pass-executive.txt",
            "builder": "pass-builder.txt",
        }
        for mode, filename in expected.items():
            sample = (self.samples / filename).read_text(encoding="utf-8")
            result = lint_draft(sample, mode=mode, config=self.config)
            self.assertEqual(result["status"], "PASS", f"{filename} failed: {result}")

    def test_ai_slop_sample_fails_expected_rules(self) -> None:
        sample = (self.samples / "fail-ai-slop.txt").read_text(encoding="utf-8")
        result = lint_draft(sample, mode="executive", channel="chat", config=self.config)
        self.assertEqual(result["status"], "FAIL")
        rules = {error["rule"] for error in result["errors"]}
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
        dash_text = "Quick update \u2014 call me later \u2013 thanks."
        dash_result = lint_draft(dash_text, mode="casual", config=self.config)
        dash_rules = {error["rule"] for error in dash_result["errors"]}
        self.assertIn("EM_DASH_BANNED", dash_rules)
        self.assertIn("EN_DASH_BANNED", dash_rules)

        allowed_dash = lint_draft(
            dash_text, mode="casual", config=self.config, allow_emdash=True
        )
        self.assertEqual(allowed_dash["status"], "PASS")

        rocket_text = "Ship it now \U0001F680\U0001F680"
        builder_result = lint_draft(rocket_text, mode="builder", config=self.config)
        self.assertEqual(builder_result["status"], "FAIL")
        self.assertIn("MODE_EMOJI_CAP", {error["rule"] for error in builder_result["errors"]})
        self.assertIn("REPEATED_EMOJI", {warning["rule"] for warning in builder_result["warnings"]})

        redline_result = lint_draft(
            "We can guarantee 100% returns this quarter.",
            mode="executive",
            config=self.config,
        )
        self.assertIn("HARD_REDLINE_1", {error["rule"] for error in redline_result["errors"]})

        weak_result = lint_draft(
            "After everything I've done for you, please just tell me what I did wrong.",
            mode="boundary",
            config=self.config,
        )
        self.assertIn("WEAK_PHRASING", {error["rule"] for error in weak_result["errors"]})

        leak_result = lint_draft(
            "Here is my lowest price because I need money urgently.",
            mode="executive",
            config=self.config,
        )
        self.assertIn("PRESSURE_LEAK", {error["rule"] for error in leak_result["errors"]})

    def test_brand_firewall_symbols_and_allow_flag(self) -> None:
        config = copy.deepcopy(DEFAULT_CONFIG)
        config["isolatedBrandTerms"] = ["@brand", "brand.io"]
        draft = "Use @brand and brand.io in this private note."
        blocked = lint_draft(draft, config=config)
        self.assertEqual(
            sum(error["rule"] == "BRAND_ISOLATION_FIREWALL" for error in blocked["errors"]),
            2,
        )
        allowed = lint_draft(draft, config=config, allow_brand_mention=True)
        self.assertNotIn(
            "BRAND_ISOLATION_FIREWALL",
            {error["rule"] for error in allowed["errors"]},
        )

    def test_every_matching_rule_is_reported(self) -> None:
        config = copy.deepcopy(DEFAULT_CONFIG)
        config["isolatedBrandTerms"] = ["@brand", "brand.io"]
        config["modes"]["executive"]["banWeakPhrasing"] = True
        draft = (
            "I hope this message finds you well. Kindly be advised. "
            "@brand and brand.io. As an AI, certainly! "
            "I am sorry to bother you. My lowest price is final."
        )
        result = lint_draft(draft, mode="executive", config=config)
        rules = [error["rule"] for error in result["errors"]]
        self.assertEqual(rules.count("STIFF_CASUAL_OPENER"), 2)
        self.assertEqual(rules.count("BRAND_ISOLATION_FIREWALL"), 2)
        self.assertEqual(rules.count("AI_FILLER_BANNED"), 2)
        self.assertEqual(rules.count("WEAK_PHRASING"), 1)
        self.assertEqual(rules.count("PRESSURE_LEAK"), 1)

    def test_casual_sure_thing_is_not_an_ai_tell(self) -> None:
        result = lint_draft("Sure thing, I can send that over.", mode="boundary")
        self.assertNotIn("AI_FILLER_BANNED", {error["rule"] for error in result["errors"]})

    def test_compound_emoji_counting(self) -> None:
        thumbs_up_with_tone = "\U0001F44D\U0001F3FD"
        family_zwj = (
            "\U0001F468\u200D\U0001F469\u200D\U0001F467\u200D\U0001F466"
        )
        star = "\u2B50"
        result = lint_draft(
            f"{thumbs_up_with_tone} {family_zwj} {star}",
            mode="casual",
            config=self.config,
        )
        self.assertEqual(result["metrics"]["emojis"], 3)

    def test_punctuation_tokens_do_not_count_as_words(self) -> None:
        result = lint_draft("hello - | world", mode="casual", config=self.config)
        self.assertEqual(result["metrics"]["words"], 2)

    def test_question_and_exclamation_warnings(self) -> None:
        result = lint_draft("Really? Why? When? Stop! Wait! Again!", mode="casual")
        warning_rules = {warning["rule"] for warning in result["warnings"]}
        self.assertIn("QUESTION_STACKING", warning_rules)
        self.assertIn("EXCLAMATION_SPAM", warning_rules)

    def test_casual_text_splitter_and_plain_words(self) -> None:
        long_text = (
            "First update is ready for final review, second milestone moves to Friday afternoon, "
            "third checklist item is already cleared, and the summary sheet is clean. Call when free."
        )
        bubbles = split_casual_text(long_text, max_words_per_bubble=12)
        self.assertGreaterEqual(len(bubbles), 3)
        self.assertEqual(bubbles[-1], "Call when free.")

        findings = audit_plain_words(
            "We should utilize this tool in order to facilitate rollout."
        )
        rules = {finding["rule"] for finding in findings}
        self.assertEqual(rules, {"UTILIZE", "IN_ORDER_TO", "FACILITATE"})

    def test_splitter_rejects_non_positive_limit(self) -> None:
        for limit in (0, -1):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                split_casual_text("A short message.", max_words_per_bubble=limit)


if __name__ == "__main__":
    unittest.main()
