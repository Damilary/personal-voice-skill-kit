"""Tests for CLI commands and standalone validate_draft.py wrapper."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from voice_skill_kit import cli  # noqa: E402


class TestCLIAndStandalone(unittest.TestCase):
    def test_cli_commands(self) -> None:
        cfg = ROOT / "examples" / "fictional-founder-voice" / "voice-config.json"
        good = ROOT / "examples" / "fictional-founder-voice" / "sample-drafts" / "pass-boundary.txt"
        bad = ROOT / "examples" / "fictional-founder-voice" / "sample-drafts" / "fail-ai-slop.txt"

        self.assertEqual(cli.main(["clock", "--tz", "UTC", "--json"]), 0)
        self.assertEqual(cli.main(["lint", "--config", str(cfg), "--mode", "boundary", "--file", str(good)]), 0)
        self.assertEqual(cli.main(["lint", "--config", str(cfg), "--mode", "executive", "--channel", "chat", "--file", str(bad)]), 1)
        self.assertEqual(cli.main(["split", "--max-words", "10", "--text", "One short note. Another line here."]), 0)

        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(
                cli.main(["init", "--slug", "test-voice", "--name", "Sam Lee", "--tz", "UTC+2", "--output-dir", tmp]),
                0,
            )
            self.assertEqual(
                cli.main(["audit-skill", "--skill-dir", str(Path(tmp) / "test-voice")]),
                0,
            )

    def test_standalone_validate_draft_script(self) -> None:
        script = ROOT / "scripts" / "validate_draft.py"
        cfg = ROOT / "examples" / "fictional-founder-voice" / "voice-config.json"
        good = ROOT / "examples" / "fictional-founder-voice" / "sample-drafts" / "pass-builder.txt"
        proc = subprocess.run(
            [sys.executable, str(script), "lint", "--config", str(cfg), "--mode", "builder", "--file", str(good)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"stderr={proc.stderr} stdout={proc.stdout}")
        self.assertIn("[PASS]", proc.stdout)


if __name__ == "__main__":
    unittest.main()
