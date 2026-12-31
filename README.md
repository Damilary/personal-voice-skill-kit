# personal-voice-skill-kit

Version 0.1.1.

A zero-dependency framework, blank skill template, and deterministic anti-AI draft linter for building a personal or founder communication skill from your own writing.

No private voice data is included. You keep your real exports and calibration pairs private; this repo gives you the structure, templates, and automated checks to keep drafted messages sounding like a real person instead of generic assistant prose.

## Why I built this

Whenever I asked an AI tool to draft a short reply or a stakeholder note, it kept giving itself away. It opened casual messages with stiff email greetings, leaned on em-dashes and therapy jargon, padded clear boundaries with apologies, and dropped polite filler into terse technical instructions.

I wanted a reusable structure that turned real writing habits into concrete, testable guardrails instead of vague adjectives like "sound natural." So I separated the engine from my private voice data completely: a clean template folder you can fill with your own calibration pairs, a configurable JSON mode table, a local clock check so greetings match the time of day, and a deterministic Python linter that fails bad drafts before you ever see them.

## Workflow

```mermaid
flowchart LR
    A["Your Private\nMessage Exports"] --> B["voice-kit init\nScaffold Skill Folder"]
    B --> C["Fill Templates\n(modes, anti-patterns,\ncalibration pairs)"]
    C --> D["voice-kit clock\nLocal Time & Greeting"]
    D --> E["Draft Message\nin Target Mode"]
    E --> F["voice-kit lint\nAnti-AI & Firewall Checks"]
    F -->|"FAIL"| E
    F -->|"PASS"| G["Ready to Review\n& Send Manually"]
```

## What is inside

- **`template/`**: Blank skill skeleton (`SKILL.md.template`, `agents/openai.yaml.template`, `references/modes.template.md`, `references/anti-patterns.template.md`, `references/calibration-pairs.template.md`). These templates are also bundled inside built wheels and checked for byte-for-byte parity.
- **`src/voice_skill_kit/`**: Installable, standard-library-only Python package:
  - `clock.py`: Fixed UTC-offset (`UTC`, `UTC+1`, `UTC-5`) and IANA timezone clock helper returning the live period and recommended greeting.
  - `config.py`: JSON voice profile schema with configurable modes (`casual`, `boundary`, `executive`, `builder`), line/word/emoji/question caps, banned cliches, isolated brand terms, and hard redlines.
  - `linter.py`: Deterministic draft validator catching em/en-dashes, AI cliches, assistant filler, stiff chat openers, brand leaks, weak/apologetic phrasing, financial-pressure leaks, compound emoji sequences, repeated emojis, question stacking, and exclamation spam. Also includes `split_casual_text` and `audit_plain_words`.
  - `scaffold.py`: Creates a ready-to-customize private skill directory from packaged resources. Non-empty destinations are protected unless `--force` is provided.
  - `skill_audit.py`: Validates flat YAML frontmatter, reference integrity, configuration, dash bans, symlinks, path containment, and common PII patterns.
- **`scripts/validate_draft.py`**: Thin repository wrapper for the installed package. Install `personal-voice-skill-kit` first; this is not a standalone copy-and-run script.
- **`scripts/check_repo.py`**: Repository privacy, attribution, packaging, and template-parity scanner.
- **`scripts/verify_wheel.py`**: Installs and tests a wheel in a temporary environment outside the checkout.
- **`examples/fictional-founder-voice/`**: Fictional profile config and pass/fail sample drafts demonstrating the rules.

## Quickstart

Install from a checkout:

```bash
python -m pip install .
```

1. Check the live greeting clock for your timezone:

```bash
voice-kit clock --tz UTC-5
```

2. Scaffold a brand-new private skill directory:

```bash
voice-kit init --slug my-voice --name "Sample Founder" --tz UTC-5 --output-dir ./private-skills
```

A non-empty target directory is protected. Pass `--force` when you intentionally want to overwrite the scaffold files:

```bash
voice-kit init --slug my-voice --name "Sample Founder" --tz UTC-5 --output-dir ./private-skills --force
```

The command does not remove unrelated files from the target directory.

3. Lint sample drafts against the fictional example profile:

```bash
voice-kit lint \
  --config examples/fictional-founder-voice/voice-config.json \
  --mode boundary \
  --file examples/fictional-founder-voice/sample-drafts/pass-boundary.txt

voice-kit lint \
  --config examples/fictional-founder-voice/voice-config.json \
  --mode executive \
  --channel chat \
  --file examples/fictional-founder-voice/sample-drafts/fail-ai-slop.txt
```

4. Split a long message into short chat bubbles:

```bash
voice-kit split --max-words 16 --text "First update is ready for review, second note lands tomorrow, and the summary sheet is clean."
```

5. Audit a scaffolded skill folder for metadata, links, dashes, symlinks, configuration, and PII:

```bash
voice-kit audit-skill --skill-dir ./private-skills/my-voice
```

To run the repository wrapper at `scripts/validate_draft.py`, install `personal-voice-skill-kit` first. For an installed command, prefer `voice-kit lint` or `python -m voice_skill_kit lint` directly.

## Configuration behavior

Top-level settings inherit the package defaults. A user-provided `modes` object replaces `DEFAULT_CONFIG["modes"]` wholesale. Individual mode objects are not deep-merged, so include every setting needed by each custom mode.

Regex rules and integer caps are validated when the configuration is loaded. Invalid regex syntax, boolean or negative values used as numeric caps, and unknown `defaultMode` names fail closed with a `ValueError`.

## Privacy boundary

Keep your personal message exports, real names, phone numbers, email addresses, and calibration pairs inside a private local directory that is never committed to a public repo. Review generated skills before sharing them. Run `python scripts/check_repo.py` before pushing changes to this kit.

## Tests and hygiene checks

Run the source-mode suite:

```bash
VOICE_KIT_TEST_SRC=1 python -m unittest discover -s tests -v
```

Run repository hygiene and privacy checks:

```bash
python scripts/check_repo.py
```

Build a wheel:

```bash
python -m build --wheel --outdir dist
```

Verify the wheel in an isolated environment outside the checkout:

```bash
python scripts/verify_wheel.py
```

The wheel verification creates a fresh virtual environment, installs the wheel without runtime dependencies, checks package metadata with `pip check`, copies `tests/` and `examples/` outside the checkout, runs the test suite, and smoke-tests each CLI command.

## Origin and attribution

Created and maintained by Abdulrahman Damilare Jimoh at [Veloce Creative](https://github.com/veloce-creative).

Licensed under the [MIT License](LICENSE). See [NOTICE](NOTICE) for attribution details.
