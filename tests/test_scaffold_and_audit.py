"""Tests for template scaffolding and skill directory auditing."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from voice_skill_kit import audit_skill_directory, scaffold_voice_skill  # noqa: E402


class TestScaffoldAndAudit(unittest.TestCase):
    def test_scaffold_produces_valid_auditable_skill(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            summary = scaffold_voice_skill(
                Path(tmp),
                skill_slug="alex-voice",
                display_name="Alex Rivera",
                timezone_spec="UTC-5",
            )
            skill_dir = Path(summary["skillPath"])
            self.assertTrue((skill_dir / "SKILL.md").is_file())
            self.assertTrue((skill_dir / "voice-config.json").is_file())
            self.assertTrue((skill_dir / "agents" / "openai.yaml").is_file())
            self.assertEqual(summary["slug"], "alex-voice")
            self.assertEqual(summary["timezone"], "UTC-5")

            audit = audit_skill_directory(skill_dir)
            self.assertTrue(audit["valid"], f"Audit failed: {audit}")
            self.assertEqual(audit["referencesChecked"], 3)

            # Injecting a fake PII email must fail the audit.
            ref_file = skill_dir / "references" / "modes.md"
            ref_file.write_text(
                ref_file.read_text(encoding="utf-8") + "\ncontact: fake.person@example-mail.invalid\n",
                encoding="utf-8",
            )
            # Still valid for non-webmail domains, now test a synthetic webmail pattern.
            ref_file.write_text(
                ref_file.read_text(encoding="utf-8") + "\n" + "user" + "@" + "outlook" + ".com\n",
                encoding="utf-8",
            )
            bad = audit_skill_directory(skill_dir)
            self.assertFalse(bad["valid"])
            self.assertTrue(any("PII_DETECTED" in e for e in bad["errors"]))

    def test_invalid_slug_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                scaffold_voice_skill(Path(tmp), skill_slug="Bad Slug!", display_name="Test")


if __name__ == "__main__":
    unittest.main()
