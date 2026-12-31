"""Tests for timezone clock and voice config validation."""

from __future__ import annotations

import datetime as dt
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from voice_skill_kit import (  # noqa: E402
    get_local_clock,
    load_voice_config,
    parse_timezone,
    validate_voice_config,
)


class TestClockAndConfig(unittest.TestCase):
    def test_clock_greetings_for_fixed_offsets(self) -> None:
        base_utc = dt.datetime(2026, 12, 31, 10, 0, tzinfo=dt.timezone.utc)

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

    def test_invalid_offset_raises(self) -> None:
        with self.assertRaises(ValueError):
            parse_timezone("UTC+25")

    def test_load_example_voice_config(self) -> None:
        cfg_path = ROOT / "examples" / "fictional-founder-voice" / "voice-config.json"
        cfg = load_voice_config(cfg_path)
        self.assertEqual(cfg["profileName"], "fictional-founder-voice")
        self.assertEqual(set(cfg["modes"].keys()), {"casual", "boundary", "executive", "builder"})
        self.assertIn("acmesideproject", cfg["isolatedBrandTerms"])

    def test_invalid_config_modes_raises(self) -> None:
        with self.assertRaises(ValueError):
            validate_voice_config({"modes": {}})


if __name__ == "__main__":
    unittest.main()
