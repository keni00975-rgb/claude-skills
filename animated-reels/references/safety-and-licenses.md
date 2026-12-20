# Safety, dependencies and licences

Audit of this skill (v1.2). Re-check the voice providers' terms before client or paid work: they change.

## What the scripts do on the network

| Script | Connects to | When | Sends |
|---|---|---|---|
| render.py | raw.githubusercontent.com/google/fonts | once, if fonts are not cached | nothing (download only; file kept only if it is a valid font) |
| tts.py | api.elevenlabs.io or api.openai.com | only the provider you choose | the narration text + your key in a header |
| tts.py `--provider openai-realtime` | api.openai.com (WebSocket, Realtime API) | only if chosen | the narration text + your key in a header |
| tts.py `--provider edge` | Microsoft's Edge read-aloud service (via the edge-tts package) | only if chosen | the narration text |
| transcribe.py `--api openai` | api.openai.com | only if chosen | the audio track |
| transcribe.py (local), voicecheck.py (also called by tts.py and check.py) | huggingface.co (faster-whisper "small" model, first run, ~500 MB) | first speech check / transcription | nothing (recognition runs locally) |
| SKILL.md step 0 | raw.githubusercontent.com (this skill, pinned commit, SHA-256 checked) | if scripts are missing | nothing |

No telemetry, no other hosts. All external commands are ffmpeg/ffprobe called with argument lists (no shell), so file names can't inject commands.

## Credentials

- Keys are read only from `ELEVENLABS_API_KEY` and `OPENAI_API_KEY` environment variables. They are never printed, written to the spec, or saved to disk by the scripts.
- Never ask the user to paste a key into the chat. Tell them to set it in their system/environment settings (or the platform's secrets settings).
- Error messages show the provider's HTTP status and reply text only.
- Base URLs can be overridden (`ELEVENLABS_BASE_URL`, `OPENAI_BASE_URL`, `OPENAI_REALTIME_URL`) only so the test suite can point the scripts at local stand-in servers; leave them unset in real use.

## Dependencies

| Dependency | Licence | Notes |
|---|---|---|
| Python 3.9+ | PSF | |
| Pillow ≥ 9.2 | MIT-CMU | image drawing |
| numpy | BSD-3 | |
| ffmpeg (with libx264) | LGPL/GPL | fine for making videos; you don't redistribute it |
| Poppins, DM Serif Display | SIL Open Font License | free for commercial videos |
| edge-tts (optional) | LGPL-3 (package) | the package licence does not cover the voice service's audio, see below |
| websockets (optional, openai-realtime) | BSD-3 | |
| faster-whisper (strongly recommended) | MIT; Whisper models MIT | proves each narration is intelligible and matches the script |

Tests only (folder `tests/`, not needed to make videos): espeak-ng (GPL-3) or Piper (MIT) with a Piper voice give the local stand-in servers a real synthetic voice.

## Voice services: commercial use

| Service | Commercial use of the audio | Conditions |
|---|---|---|
| ElevenLabs | Paid plans | Free plan is non-commercial and requires crediting ElevenLabs. Don't clone a voice without the owner's consent. Terms: https://elevenlabs.io/terms-of-use and https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform |
| OpenAI TTS (speech endpoint and Realtime) | Yes | Usage policies require telling listeners clearly that the voice is AI-generated (e.g. "AI voice" in the caption). Terms: https://openai.com/policies/service-terms/ and https://openai.com/policies/usage-policies/ |
| Edge voices (edge-tts) | Not confirmed | edge-tts is an unofficial client for the Edge browser's read-aloud service. Microsoft has not publicly confirmed rights to use or redistribute its audio commercially, and the service can change without notice. Use it for drafts and personal tests; for commercial production use Azure AI Speech, which has published commercial terms. |
| User's own voice | Yes | Their recording, their rights. |

## Download integrity

SKILL.md downloads the scripts from a fixed commit (a tag can be moved, a commit cannot) and compares each file's SHA-256 with the value written in SKILL.md before saving it. Any mismatch stops the install. When the scripts change, a release updates both the commit and the hashes.

## Model retirements to watch

| Model | Used by | Announced retirement | Plan |
|---|---|---|---|
| gpt-4o-mini-tts | tts.py `openai-speech` | 2027-01-06 | switch the `openai` alias to `openai-realtime` after testing it |
| whisper-1 | transcribe.py `--api openai` | 2027-02-26 (third-party report; confirm on OpenAI's deprecations page) | use local faster-whisper (default) for word timings |

## Content rights

- Music, photos, logos and footage must be the user's own or properly licensed.
- Don't imitate a real person's voice or likeness without permission; don't present invented quotes, studies or testimonials as real.
- Label AI-generated voice where the provider or platform requires it (Instagram, TikTok and YouTube have AI-content labels).
