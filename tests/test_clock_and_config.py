"""Tests for timezone clock and voice config validation."""

from __future__ import annotations

import datetime as dt
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if os.environ.get("VOICE_KIT_TEST_SRC") == "1":
    sys.path.insert(0, str(ROOT / "src"))

from voice_skill_kit import (
    get_local_clock,
    load_voice_config,
    parse_timezone,
    validate_voice_config,
)


class TestClockAndConfig(unittest.TestCase):
    def test_clock_greetings_for_fixed_offsets(self) -> None:
        base_utc = dt.datetime(2026, 12, 31, 10, 0, tzinfo=dt.UTC)

        morning = get_local_clock("UTC+1", now_utc=base_utc)
        self.assertEqual(morning["period"], "morning")
        self.assertEqual(morning["recommended_greeting"], "Good morning")
        self.assertEqual(morning["timezone"], "UTC+1")

        afternoon = get_local_clock("UTC+4", now_utc=base_utc)
        self.assertEqual(afternoon["period"], "afternoon")
        self.assertEqual(afternoon["recommended_greeting"], "Good afternoon")

        evening = get_local_clock("UTC+9:30", now_utc=base_utc)
        self.assertEqual(evening["period"], "evening")
        self.assertEqual(evening["recommended_greeting"], "Good evening")

        west = get_local_clock("UTC-5", now_utc=base_utc)
        self.assertEqual(west["time_24h"], "05:00")
        self.assertEqual(west["recommended_greeting"], "Good morning")

    def test_invalid_offsets_and_real_world_bounds(self) -> None:
        for offset in ("UTC+25", "UTC+14:30", "UTC-12:01", "UTC+1:60"):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                parse_timezone(offset)

        self.assertEqual(parse_timezone("UTC+14:00")[1], "UTC+14")
        self.assertEqual(parse_timezone("UTC-12:00")[1], "UTC-12")

    def test_load_example_voice_config(self) -> None:
        config_path = ROOT / "examples" / "fictional-founder-voice" / "voice-config.json"
        config = load_voice_config(config_path)
        self.assertEqual(config["profileName"], "fictional-founder-voice")
        self.assertEqual(set(config["modes"]), {"casual", "boundary", "executive", "builder"})
        self.assertIn("acmesideproject", config["isolatedBrandTerms"])

    def test_invalid_config_modes_and_default_mode_raise(self) -> None:
        with self.assertRaises(ValueError):
            validate_voice_config({"modes": {}})
        with self.assertRaisesRegex(ValueError, "defaultMode"):
            validate_voice_config({"defaultMode": "casul"})

    def test_modes_replace_defaults_wholesale(self) -> None:
        config = validate_voice_config(
            {"modes": {"compact": {"maxLines": 2}}, "defaultMode": "compact"}
        )
        self.assertEqual(set(config["modes"]), {"compact"})
        self.assertEqual(config["modes"]["compact"], {"maxLines": 2})

    def test_bool_values_are_not_accepted_as_integer_caps(self) -> None:
        for field in ("maxLines", "maxWords", "maxEmojis"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_voice_config(
                    {"modes": {"compact": {field: True}}, "defaultMode": "compact"}
                )

    def test_bool_and_negative_question_and_exclamation_caps_are_rejected(self) -> None:
        for field in ("maxQuestions",):
            for value in (True, -1):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    validate_voice_config(
                        {
                            "modes": {"compact": {field: value}},
                            "defaultMode": "compact",
                        }
                    )

        for value in (True, -1):
            with self.subTest(maxExclamationRatePerDraft=value), self.assertRaises(ValueError):
                validate_voice_config({"maxExclamationRatePerDraft": value})

    def test_regex_lists_and_banned_cliches_are_validated(self) -> None:
        for field in (
            "aiFillerPatterns",
            "stiffCasualOpeners",
            "weakPhrasingPatterns",
            "pressureLeakPatterns",
            "hardRedlines",
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_voice_config({field: ["["]})
            with self.subTest(field=f"{field}-type"), self.assertRaises(ValueError):
                validate_voice_config({field: "not-a-list"})

        with self.assertRaises(ValueError):
            validate_voice_config({"bannedCliches": [{"id": "BAD", "pattern": "["}]})
        with self.assertRaises(ValueError):
            validate_voice_config({"bannedCliches": ["not-an-object"]})


if __name__ == "__main__":
    unittest.main()
