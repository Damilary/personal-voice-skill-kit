"""Tests for bundled templates, scaffolding safety, and skill auditing."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if os.environ.get("VOICE_KIT_TEST_SRC") == "1":
    sys.path.insert(0, str(ROOT / "src"))

from voice_skill_kit import (
    audit_skill_directory,
    parse_flat_frontmatter,
    scaffold_voice_skill,
)


class TestScaffoldAndAudit(unittest.TestCase):
    def test_scaffold_produces_valid_skill_and_escapes_yaml_values(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            display_name = 'Sample "Founder": Studio'
            summary = scaffold_voice_skill(
                Path(temporary),
                skill_slug="sample-founder",
                display_name=display_name,
                timezone_spec="UTC-5",
            )
            skill_dir = Path(summary["skillPath"])
            skill_file = skill_dir / "SKILL.md"
            self.assertTrue(skill_file.is_file())
            self.assertTrue((skill_dir / "voice-config.json").is_file())
            self.assertTrue((skill_dir / "agents" / "openai.yaml").is_file())
            self.assertEqual(summary["slug"], "sample-founder")
            self.assertEqual(summary["timezone"], "UTC-5")

            frontmatter = parse_flat_frontmatter(skill_file.read_text(encoding="utf-8"))
            self.assertEqual(
                frontmatter["description"],
                f"Private communication voice skill for {display_name}.",
            )
            agent_config = (skill_dir / "agents" / "openai.yaml").read_text(encoding="utf-8")
            self.assertIn('display_name: "Sample \\"Founder\\": Studio"', agent_config)

            audit = audit_skill_directory(skill_dir)
            self.assertTrue(audit["valid"], f"Audit failed: {audit}")
            self.assertEqual(audit["referencesChecked"], 3)

    def test_display_name_rejects_newlines_and_control_characters(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            for display_name in ("Line one\nname", "Line one\rname", "Name\x00"):
                with self.subTest(display_name=repr(display_name)), self.assertRaises(ValueError):
                    scaffold_voice_skill(
                        Path(temporary),
                        skill_slug="safe-name",
                        display_name=display_name,
                    )

    def test_nonempty_scaffold_requires_force(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            scaffold_voice_skill(root, skill_slug="safe-name", display_name="Sample Founder")
            skill_file = root / "safe-name" / "SKILL.md"
            skill_file.write_text("protected content\n", encoding="utf-8")

            with self.assertRaises(FileExistsError):
                scaffold_voice_skill(root, skill_slug="safe-name", display_name="Changed Name")
            self.assertEqual(skill_file.read_text(encoding="utf-8"), "protected content\n")

            scaffold_voice_skill(
                root,
                skill_slug="safe-name",
                display_name="Changed Name",
                force=True,
            )
            self.assertNotEqual(skill_file.read_text(encoding="utf-8"), "protected content\n")

    def test_invalid_slug_edge_cases_rejected(self) -> None:
        invalid_slugs = (
            "Bad Slug!",
            "-leading",
            "trailing-",
            "double--hyphen",
            "x" * 65,
        )
        with tempfile.TemporaryDirectory() as temporary:
            for slug in invalid_slugs:
                with self.subTest(slug=slug), self.assertRaises(ValueError):
                    scaffold_voice_skill(
                        Path(temporary),
                        skill_slug=slug,
                        display_name="Sample Founder",
                    )

    def test_skill_audit_detects_reference_dashes_orphans_and_path_mismatches(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            summary = scaffold_voice_skill(
                Path(temporary),
                skill_slug="audit-sample",
                display_name="Sample Founder",
            )
            skill_dir = Path(summary["skillPath"])
            refs = skill_dir / "references"

            (refs / "orphan.md").write_text(
                "Orphan reference with an en dash \u2013 and em dash \u2014.\n",
                encoding="utf-8",
            )
            (refs / "unlinked.txt").write_text("An unlinked non-Markdown reference.", encoding="utf-8")
            (refs / "Upper.md").write_text("Uppercase path sample.\n", encoding="utf-8")
            (refs / "nested").mkdir()
            (refs / "nested" / "deep.md").write_text("Nested path sample.\n", encoding="utf-8")

            skill_file = skill_dir / "SKILL.md"
            skill_file.write_text(
                skill_file.read_text(encoding="utf-8")
                + "\nSee references/Upper.md.\nAn em dash \u2014 in the skill.\n",
                encoding="utf-8",
            )
            report = audit_skill_directory(skill_dir)
            errors = "\n".join(report["errors"])
            self.assertIn("ORPHAN_REFERENCE: references/orphan.md", errors)
            self.assertIn("ORPHAN_REFERENCE: references/unlinked.txt", errors)
            self.assertIn("REFERENCE_EN_DASH: references/orphan.md", errors)
            self.assertIn("REFERENCE_EM_DASH: references/orphan.md", errors)
            self.assertIn("SKILL_MD_EM_DASH", errors)
            self.assertIn("REFERENCE_PATH_MISMATCH: references/Upper.md", errors)
            self.assertIn("REFERENCE_PATH_MISMATCH: references/nested/deep.md", errors)

    def test_skill_audit_validates_voice_config(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            summary = scaffold_voice_skill(
                Path(temporary),
                skill_slug="config-audit",
                display_name="Sample Founder",
            )
            config_path = Path(summary["skillPath"]) / "voice-config.json"
            config_path.write_text('{"modes": {}}\n', encoding="utf-8")
            report = audit_skill_directory(Path(summary["skillPath"]))
            self.assertTrue(
                any(error.startswith("VOICE_CONFIG_INVALID:") for error in report["errors"])
            )

    def test_skill_audit_scans_extended_pii_patterns_in_references(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            summary = scaffold_voice_skill(
                Path(temporary),
                skill_slug="privacy-audit",
                display_name="Sample Founder",
            )
            skill_dir = Path(summary["skillPath"])
            reference = skill_dir / "references" / "modes.md"
            contact_values = [
                "mail" + "@" + "icloud.com",
                "mail" + "@" + "proton.me",
                "mail" + "@" + "protonmail.com",
                "sk-" + "A" * 25,
                "sk-proj-" + "H" * 25,
                "ghp_" + "B" * 25,
                "github" + "_pat_" + "C" * 25,
                "AKIA" + "D" * 16,
                "AIza" + "E" * 35,
                "xoxb-" + "F" * 20,
                "xoxp-" + "G" * 20,
                "+" + "234" + " 803 123 4567",
                "0" + "803" + "123" + "4567",
                "C:" + "\\" + "Users" + "\\" + "private" + "\\" + "notes.txt",
                "/home/" + "private" + "/notes.txt",
            ]
            reference.write_text(
                reference.read_text(encoding="utf-8") + "\n" + "\n".join(contact_values),
                encoding="utf-8",
            )
            report = audit_skill_directory(skill_dir)
            labels = {
                error.split("(", 1)[1].split(")", 1)[0]
                for error in report["errors"]
                if error.startswith("PII_DETECTED")
            }
            self.assertTrue(
                {
                    "WEBMAIL_ADDRESS",
                    "API_KEY",
                    "INTERNATIONAL_PHONE",
                    "NIGERIAN_LOCAL_PHONE",
                    "LOCAL_WINDOWS_HOME_PATH",
                    "LOCAL_POSIX_HOME_PATH",
                }.issubset(labels),
                labels,
            )

    def test_skill_audit_rejects_symlinks_and_outside_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            outside = root / "outside"
            outside.mkdir()
            outside_skill = outside / "SKILL.md"
            outside_skill.write_text(
                "---\nname: outside\ndescription: external\nversion: \"1\"\nlicense: MIT\n---\n",
                encoding="utf-8",
            )
            outside_config = outside / "voice-config.json"
            outside_config.write_text('{"modes": {}}\n', encoding="utf-8")
            outside_reference = outside / "external.md"
            outside_reference.write_text("External reference.\n", encoding="utf-8")

            try:
                skill_link_dir = root / "skill-link"
                skill_link_dir.mkdir()
                (skill_link_dir / "SKILL.md").symlink_to(outside_skill)

                config_link_dir = root / "config-link"
                scaffold_voice_skill(
                    root,
                    skill_slug="config-link",
                    display_name="Sample Founder",
                )
                config_path = config_link_dir / "voice-config.json"
                config_path.unlink()
                config_path.symlink_to(outside_config)

                references_link_dir = root / "references-link"
                scaffold_voice_skill(
                    root,
                    skill_slug="references-link",
                    display_name="Sample Founder",
                )
                references_dir = references_link_dir / "references"
                (references_dir / "external.md").symlink_to(outside_reference)
                (references_dir / "external-directory").symlink_to(
                    outside,
                    target_is_directory=True,
                )
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"Symlink creation is unavailable on this runner: {exc}")

            skill_report = audit_skill_directory(skill_link_dir)
            self.assertIn("SYMLINK_NOT_ALLOWED: SKILL.md", skill_report["errors"])
            self.assertIn("PATH_OUTSIDE_SKILL: SKILL.md", skill_report["errors"])

            config_report = audit_skill_directory(config_link_dir)
            self.assertIn("SYMLINK_NOT_ALLOWED: voice-config.json", config_report["errors"])
            self.assertIn("PATH_OUTSIDE_SKILL: voice-config.json", config_report["errors"])

            references_report = audit_skill_directory(references_link_dir)
            self.assertIn(
                "SYMLINK_NOT_ALLOWED: references/external.md",
                references_report["errors"],
            )
            self.assertIn(
                "PATH_OUTSIDE_SKILL: references/external.md",
                references_report["errors"],
            )
            self.assertIn(
                "SYMLINK_NOT_ALLOWED: references/external-directory",
                references_report["errors"],
            )
            self.assertIn(
                "PATH_OUTSIDE_SKILL: references/external-directory",
                references_report["errors"],
            )

    def test_public_and_package_templates_are_byte_identical(self) -> None:
        public_template = ROOT / "template"
        package_template = ROOT / "src" / "voice_skill_kit" / "_template"
        if not public_template.is_dir() or not package_template.is_dir():
            self.skipTest("The isolated wheel fixture intentionally copies only tests and examples.")
        public_files = {
            path.relative_to(public_template).as_posix(): path.read_bytes()
            for path in public_template.rglob("*")
            if path.is_file()
        }
        packaged_files = {
            path.relative_to(package_template).as_posix(): path.read_bytes()
            for path in package_template.rglob("*")
            if path.is_file()
        }
        self.assertEqual(public_files, packaged_files)


if __name__ == "__main__":
    unittest.main()
