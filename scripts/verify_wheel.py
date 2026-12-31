#!/usr/bin/env python3
"""Verify the built wheel from an isolated environment outside the checkout."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path


def _run(command: list[str], *, cwd: Path, env: dict[str, str]) -> None:
    print("$ " + " ".join(str(part) for part in command), flush=True)
    subprocess.run(command, cwd=cwd, env=env, check=True)


def main() -> int:
    repository_root = Path(__file__).resolve().parent.parent
    wheel_files = sorted((repository_root / "dist").glob("*.whl"))
    if not wheel_files:
        print("No wheel found in dist/. Build the wheel before running this script.", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory(prefix="voice-kit-wheel-") as temporary:
        work_dir = Path(temporary).resolve()
        environment_dir = work_dir / "venv"
        venv.EnvBuilder(with_pip=True).create(environment_dir)
        if os.name == "nt":
            python = environment_dir / "Scripts" / "python.exe"
            console_script = environment_dir / "Scripts" / "voice-kit.exe"
        else:
            python = environment_dir / "bin" / "python"
            console_script = environment_dir / "bin" / "voice-kit"

        environment = os.environ.copy()
        environment.pop("VOICE_KIT_TEST_SRC", None)
        environment.pop("PYTHONPATH", None)

        _run(
            [str(python), "-m", "pip", "install", "--no-deps", str(wheel_files[-1])],
            cwd=work_dir,
            env=environment,
        )
        _run([str(python), "-m", "pip", "check"], cwd=work_dir, env=environment)

        shutil.copytree(repository_root / "tests", work_dir / "tests")
        shutil.copytree(repository_root / "examples", work_dir / "examples")
        _run(
            [str(python), "-m", "unittest", "discover", "-s", str(work_dir / "tests"), "-v"],
            cwd=work_dir,
            env=environment,
        )

        _run([str(console_script), "--version"], cwd=work_dir, env=environment)
        _run([str(console_script), "--help"], cwd=work_dir, env=environment)
        output_dir = work_dir / "generated"
        skill_dir = output_dir / "wheel-smoke"
        _run(
            [
                str(console_script), "init", "--slug", "wheel-smoke",
                "--name", "Sample Founder", "--output-dir", str(output_dir),
            ],
            cwd=work_dir,
            env=environment,
        )
        _run(
            [str(console_script), "audit-skill", "--skill-dir", str(skill_dir)],
            cwd=work_dir,
            env=environment,
        )
        _run(
            [
                str(console_script), "lint",
                "--config", str(work_dir / "examples" / "fictional-founder-voice" / "voice-config.json"),
                "--mode", "boundary",
                "--file", str(
                    work_dir / "examples" / "fictional-founder-voice" / "sample-drafts" / "pass-boundary.txt"
                ),
            ],
            cwd=work_dir,
            env=environment,
        )
        _run(
            [str(console_script), "split", "--text", "First note. Second note."],
            cwd=work_dir,
            env=environment,
        )
        _run(
            [str(console_script), "clock", "--tz", "UTC", "--json"],
            cwd=work_dir,
            env=environment,
        )

    print("PASS: isolated wheel install, pip check, tests, init, audit-skill, lint, split, and clock.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
