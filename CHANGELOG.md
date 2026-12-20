# Changelog

All notable changes, per skill. Versions follow `MAJOR.MINOR.PATCH`: a new major means the way you use the skill changed, a minor adds abilities, a patch fixes problems. Each release is tagged in git as `skill-name-vX.Y.Z`.

## n8n-automation

### 1.2 (2026-12-20)
- Workflow checker reports three severities: CRITICAL, ERROR and WARN.
- Detects 31 kinds of leaked secrets and analyses every webhook path for missing responses.
- `$env` usage is flagged as an error; integration test plan added in `tests/INTEGRATION.md`.
- README with validation table.

## animated-reels

### 1.2.1 (2026-12-20)
- Every narration is validated with speech recognition (`scripts/voicecheck.py`); bad audio is regenerated, never saved.
- `check.py` listens to the final MP4 and compares the narration with the script.
- Script downloads pinned to one commit with a SHA-256 check per file.
- Export: H.264 High profile, AAC audio, two-pass loudness at -14 LUFS, music ducking.
- Roadmap for 1.3 to 1.5 documented in `ROADMAP.md` (not implemented).

### 1.0 (2026-12-19)
- First release: paper, 3D and presenter styles, 14 layouts, word-by-word captions, narration through ElevenLabs, OpenAI or Edge voices.

## prompt-engineer

### 1.2 (2026-12-12)
- Image prompts as descriptive sentences, prompt chaining and structured JSON output.
- Checks prompts for passwords and personal data; shows size before and after.
- Leaner instructions; does not trigger for literal translation.

### 1.1 (2026-12-12)
- First public release: works for any topic, person, language and AI, with a clear scope so it does not clash with other skills.

## business-strategist

### 2.4 (2026-12-03)
- Uses any data the user shares (budget, skills, location) without requiring it.

### 2.3 (2026-12-03)
- A chosen sector or channel narrows the ideas; online ideas include customer acquisition cost.

### 2.2 (2026-12-03)
- First public release with Explorer, Analyst and Executor modes.
