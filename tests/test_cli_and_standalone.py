"""Tests for CLI commands, error handling, and the thin installed-package wrapper."""

from __future__ import annotations

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if os.environ.get("VOICE_KIT_TEST_SRC") == "1":
    sys.path.insert(0, str(ROOT / "src"))

from voice_skill_kit import cli  # noqa: E402


class TestCLIAndStandalone(unittest.TestCase):
    def test_cli_commands_and_version(self) -> None:
        config = ROOT / "examples" / "fictional-founder-voice" / "voice-config.json"
        good = ROOT / "examples" / "fictional-founder-voice" / "sample-drafts" / "pass-boundary.txt"
        bad = ROOT / "examples" / "fictional-founder-voice" / "sample-drafts" / "fail-ai-slop.txt"

        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as version_exit:
                cli.main(["--version"])
            self.assertEqual(version_exit.exception.code, 0)
            self.assertEqual(cli.main(["clock", "--tz", "UTC", "--json"]), 0)
            self.assertEqual(
                cli.main(["lint", "--config", str(config), "--mode", "boundary", "--file", str(good)]),
                0,
            )
            self.assertEqual(
                cli.main(["lint", "--config", str(config), "--mode", "executive", "--channel", "chat", "--file", str(bad)]),
                1,
            )
            self.assertEqual(cli.main(["split", "--max-words", "10", "--text", "One short note. Another line here."]), 0)

            with tempfile.TemporaryDirectory() as temporary:
                self.assertEqual(
                    cli.main(
                        [
                            "init", "--slug", "test-voice", "--name", "Sample Founder",
                            "--tz", "UTC+2", "--output-dir", temporary,
                        ]
                    ),
                    0,
                )
                self.assertEqual(
                    cli.main(["audit-skill", "--skill-dir", str(Path(temporary) / "test-voice")]),
                    0,
                )

    def test_standalone_wrapper_requires_installed_package(self) -> None:
        script = ROOT / "scripts" / "validate_draft.py"
        if not script.is_file():
            self.skipTest("Repository wrapper is not part of the isolated tests/ and examples/ wheel fixture.")
        config = ROOT / "examples" / "fictional-founder-voice" / "voice-config.json"
        good = ROOT / "examples" / "fictional-founder-voice" / "sample-drafts" / "pass-builder.txt"
        environment = os.environ.copy()
        source_path = str(ROOT / "src")
        environment["PYTHONPATH"] = os.pathsep.join(
            part for part in (source_path, environment.get("PYTHONPATH", "")) if part
        )
        process = subprocess.run(
            [
                sys.executable, str(script), "lint", "--config", str(config),
                "--mode", "builder", "--file", str(good),
            ],
            capture_output=True,
            text=True,
            check=False,
            env=environment,
        )
        self.assertEqual(process.returncode, 0, f"stderr={process.stderr} stdout={process.stdout}")
        self.assertIn("[PASS]", process.stdout)

    def test_init_refuses_nonempty_target_until_force(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            skill_dir = Path(temporary) / "protected"
            skill_dir.mkdir()
            existing = skill_dir / "SKILL.md"
            existing.write_text("keep this content\n", encoding="utf-8")

            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                result = cli.main(
                    ["init", "--slug", "protected", "--name", "Sample Founder", "--output-dir", temporary]
                )
            self.assertEqual(result, 2)
            self.assertIn("not empty", stderr.getvalue())
            self.assertEqual(existing.read_text(encoding="utf-8"), "keep this content\n")

            with contextlib.redirect_stdout(io.StringIO()):
                forced = cli.main(
                    [
                        "init", "--slug", "protected", "--name", "Sample Founder",
                        "--output-dir", temporary, "--force",
                    ]
                )
            self.assertEqual(forced, 0)
            self.assertNotEqual(existing.read_text(encoding="utf-8"), "keep this content\n")

    def test_cli_file_and_json_errors_return_two_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            invalid_json = Path(temporary) / "invalid.json"
            invalid_json.write_text("{", encoding="utf-8")
            missing_file = Path(temporary) / "missing.txt"

            for arguments in (
                ["lint", "--config", str(invalid_json), "--text", "Hello"],
                ["lint", "--config", str(Path(temporary) / "absent.json"), "--text", "Hello"],
                ["lint", "--file", str(missing_file)],
            ):
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    result = cli.main(arguments)
                self.assertEqual(result, 2)
                self.assertIn("error:", stderr.getvalue())
                self.assertNotIn("Traceback", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
