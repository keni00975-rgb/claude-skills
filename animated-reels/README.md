# animated-reels (v1.2.1)

A Claude skill that turns an idea into a finished vertical video (Reels, TikTok, Shorts; 1080×1920 MP4) with script, narration, word-by-word captions and motion graphics. Everything renders locally with Python and ffmpeg: no paid video tool, no watermark.

## Styles

| Style | Best for |
|---|---|
| `paper` | Stories, lifestyle, tips (cut-out paper look, torn-paper transitions) |
| `3d` | Tech, data, money (soft extruded shapes, zoom transitions) |
| `presenter` | Your own talking video with captions and pop-up graphics |

## What it does

1. Short brief with sensible defaults (topic, audience, style, length, voice).
2. Researches facts and writes a hook-first script and storyboard.
3. Narration through ElevenLabs, OpenAI, Edge voices, your own recording, or no voice.
4. Every narration is checked by speech recognition; bad audio is regenerated, never kept.
5. Renders a contact sheet first, then the final MP4 (H.264, AAC, -14 LUFS).
6. `check.py` inspects the final file: format, frozen or black frames, loudness, clipping, and whether the narration matches the script.

## Requirements

- Python 3, `pillow`, `numpy`, and `ffmpeg` on the PATH.
- Recommended: `faster-whisper` (local speech check and transcription).
- Optional: a voice provider key set as an environment variable (`ELEVENLABS_API_KEY` or `OPENAI_API_KEY`). Never paste keys into the chat.

## Install

- **Claude.ai:** zip this folder and upload it under **Plugins** (or *Customize → Skills*). If only `SKILL.md` is kept, the skill downloads its scripts from a pinned commit and checks each file's SHA-256 before running anything.
- **Claude Code:** copy this folder to `~/.claude/skills/animated-reels/`.

## Use

- "Make a 30-second reel about how compound interest works."
- "Turn this post into a reel in the paper style."
- "Add captions and graphics to my talking video."

## Files

| Path | Purpose |
|---|---|
| `SKILL.md` | The skill: workflow, voice options, quality checklist |
| `scripts/render.py` | Renderer (14 layouts, three styles, captions, transitions) |
| `scripts/tts.py` | Narration from several providers, with validation |
| `scripts/voicecheck.py` | Audio and speech-recognition check for any narration |
| `scripts/transcribe.py` | Word timings from a recording (local or OpenAI) |
| `scripts/check.py` | Final file inspection with a JSON report |
| `references/` | Spec format, script guide, scene recipes, safety and licences |
| `tests/` | Audio chain test with fake providers |
| `ROADMAP.md` | Planned features (not implemented yet) |

## Limits

The 3D look is stylised, not cinematic. Rendering takes about 1–2× the video length. Music, logos, photos and voices must be yours or licensed.

## License

[CC BY-NC 4.0](../LICENSE): free to use and adapt with credit to Kenneth ([keni00975-rgb/claude-skills](https://github.com/keni00975-rgb/claude-skills)); no commercial use without permission.
