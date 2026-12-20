---
name: animated-reels
description: Creates finished vertical animated videos (Reels, TikTok, Shorts; 1080x1920 MP4) from a topic or idea, with script, narration, word-by-word captions and motion graphics, in three looks: paper cut-out, soft 3D, or the user talking to camera with captions and pop-up graphics. Use whenever someone wants a reel, short, TikTok, explainer or animated vertical video, even if they only say "make a video about X", "turn this post into a reel" or "add captions to my talking video". Not for editing long horizontal videos or generating realistic AI footage.
---

# Animated Reels

Turn an idea into a ready-to-post vertical video. You write the script, pick the scenes, generate (or receive) the voice, and render the MP4 with the bundled scripts. Everything runs locally with Python, Pillow, numpy and ffmpeg: no paid video tool, no watermark.

Reply in the user's language. Assume the user may not program: you run every command, and you only ask them for what needs their account (an API key set in their environment, a recording of their voice, a video file).

## 0. Get the scripts

The renderer lives in `scripts/` next to this file. If that folder is missing (some installs keep only SKILL.md), download it once. The download is pinned to one commit and every file is checked against its SHA-256 before it is saved; on a mismatch nothing is run.

```bash
mkdir -p reels && cd reels && python3 - <<'PY'
import hashlib, os, urllib.request
COMMIT = "505dd6c2de31565411ab6f445ac8763d10e3f4de"
FILES = {
    "scripts/check.py": "bd341a01ac6f2d76a1174c3ac00ad74074d5793022322ab61d30b5c091bbfe4e",
    "scripts/render.py": "cf0d111dac6798122920ec2be538cd10349a9542de99705579512e0cd7d03f82",
    "scripts/transcribe.py": "68a51254db789a9750fef99a7caeb7f7ef74f528c7f7d838828db09da86b3672",
    "scripts/tts.py": "402da95b6e7bf7552035145b4a7c6bdfd99c503af1288e3c4f204e882c12c667",
    "scripts/voicecheck.py": "0b1b22f238afc01b38510552e3ef12cc79633894be2d47a6c182c892e697bf82",
    "references/safety-and-licenses.md": "83243b07151a55d23959af6c70053df2a7524549706ef870a868235ab902459c",
    "references/scene-recipes.md": "695df956be20af04ff0c9c8f727fc022ef3a49530a8a22c61cf0cfe572642b49",
    "references/script-guide.md": "eebfbf3d09318dbd0b6391e2d4c44c9664be2e9329e6ae688942fd37e28b60ee",
    "references/spec.md": "4a49fca9aa173589af252b3ef9ce36310ee397c1a8168f1947baea9fc4dde0ae",
}
base = f"https://raw.githubusercontent.com/keni00975-rgb/claude-skills/{COMMIT}/animated-reels/"
got = {}
for path, digest in FILES.items():  # verify everything first, write only if all match
    data = urllib.request.urlopen(base + path, timeout=30).read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise SystemExit(f"checksum mismatch for {path}: nothing was saved, do not run anything")
    got[path] = data
for path, data in got.items():
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").write(data)
print("all files verified")
PY
pip install "pillow>=9.2" numpy >/dev/null   # ffmpeg must be on PATH
pip install faster-whisper >/dev/null         # local speech check of every narration (strongly recommended)
```

Read `references/spec.md` before writing your first spec.

## 1. Brief (one short message, then go)

Collect only what changes the video. Use sensible defaults for anything the user didn't say and state them in one line.

| Item | Default |
|---|---|
| Topic and goal (teach, sell, grow followers) | from the request |
| Audience and platform | infer from the topic; Reels/TikTok/Shorts share the same 9:16 format |
| Look: `paper`, `3d` or `presenter` | `paper` for stories/lifestyle, `3d` for tech/data/money, `presenter` only if they send a video of themselves |
| Length | 30–45 s (about 80–110 spoken words); set `target_seconds` in the spec |
| Voice | see step 3 |
| Theme (colours) | paper `kraft`, 3d `candy` |
| Call to action | "follow for more" style ending |

### Visual identity

Default: paper `kraft` and 3D `candy` (high contrast, strong colours, readable on a phone). Other presets stay available on request: `ivory` (calm, editorial serif titles), `pastel`, `midnight`, `mint`. For a brand, pass a custom palette (`theme` as a dict or `colors` overrides, see spec.md); the renderer checks its contrast and warns if text or captions would be hard to read.

Keep one video consistent: one style, one theme, one title font, accents used in the same order, the same caption mode throughout. Mix styles only in presenter videos (talking head + cutaways in one material).

## 2. Research and accuracy

If the script states facts, numbers, statistics, scientific, health, legal or historical claims, check them before writing:

1. Search reliable sources (official bodies, peer-reviewed work, primary data, reputable press). Prefer recent data and note the year.
2. Use a number only if you found it in a source; round honestly ("about 9 in 10") and keep its meaning (a survey of 1,000 people is not "everyone").
3. Never invent statistics, studies, quotes or sources. If you cannot verify a claim, drop it or rephrase it as opinion/experience, and tell the user.
4. Give the user a short source list (claim → link) with the script, and suggest one source to cite in the post caption when it matters.
5. Without web access, ask the user for their sources or write the script without hard numbers.
6. Numbers in the reference guides are placeholders (`[X]%`): they show the shape of a line and are never data.

## 3. Script and storyboard

Read `references/script-guide.md`. In short:

- **Hook in the first 1.5 s**: a bold claim, a number, or a question. Never start with "Hi, today I'll talk about".
- **One idea per scene**, 2–5 s each, 6–10 scenes. A new visual at least every 3 s keeps retention.
- **Spoken text and on-screen text differ**: the narration says the full sentence; the screen shows 2–6 key words. Captions already show the speech, so layouts carry the *idea*, not a transcript.
- **Keep curiosity open**: promise something early ("the third one surprises people") and pay it off later; use a mini story (situation → tension → turn → lesson) when the topic allows.
- **Be specific, not generic**: concrete numbers, names, examples and before/after beat advice anyone could give. Cut any line that would fit any video on the topic.
- **Match the audience**: vocabulary, slang and pace for who is watching; no jargon without a quick translation.
- **Pay off the hook** before the end, then one natural call to action that follows from the content.

Show the user the script as a numbered table (scene, narration, what appears on screen) and ask for a quick OK before spending money on voice. If they already approved the idea and asked you to just make it, skip the wait.

Pick a layout per scene from `references/scene-recipes.md` (hook, stat, bullets, compare, steps, bars, icon, quote, cta, image; presenter overlays: title, badge, lower_third, none). Vary layouts: never the same one twice in a row.

## 4. Voice

Offer the options that fit, with the cost in plain words:

| Option | Cost | Commercial use | Timing for captions | Command |
|---|---|---|---|---|
| ElevenLabs | paid per character | paid plans only (free plan: non-commercial, credit required) | exact, per word | `python scripts/tts.py spec.json --provider elevenlabs --voice <voice_id> --language pt` |
| OpenAI | a few cents per minute | yes; viewers must be told the voice is AI-generated | estimated, or exact with `--align` | `python scripts/tts.py spec.json --provider openai --voice coral --style "warm, upbeat, Brazilian Portuguese"` |
| Edge voices (Microsoft read-aloud, unofficial access) | free | commercial rights not confirmed: drafts and personal tests; Azure AI Speech for commercial work | exact, per word | `pip install edge-tts` then `--provider edge --voice pt-BR-AntonioNeural` |
| User's own voice | free | yes | exact via transcription | user records one take; see below |
| No voice (music + captions only) | free | yes (music must be licensed) | estimated from reading speed | skip this step |

Terms change: before a client or paid project, confirm the provider's current terms (links in `references/safety-and-licenses.md`).

**OpenAI migration.** `--provider openai` is an alias for the current backend, `openai-speech` (`gpt-4o-mini-tts`, announced to retire on 2027-01-06; the script warns 60 days ahead and stops after it). The named replacement, `gpt-realtime-2.1-mini`, only works through the Realtime API, implemented as `--provider openai-realtime` and marked experimental: test it on one scene, listen, and only then switch the alias in `tts.py` (`OPENAI_DEFAULT`). `python scripts/tts.py --list` shows each provider's status and dates.

API keys come only from environment variables (`ELEVENLABS_API_KEY`, `OPENAI_API_KEY`). Never ask the user to paste a key into the chat; tell them where to set it instead. If a key is missing, fall back to a free option and say so.

`tts.py` writes `audio/sNN.mp3` per scene and adds `audio` and `words` to each scene in the spec. Use `--only 3 5` to redo single scenes, and `--align` to get exact word timings by local transcription when the provider returns none (captions keep the script's words; only the timings come from the audio).

**Every clip is validated before it is kept** (`scripts/voicecheck.py`): it is rejected if it is empty, truncated, silent, far too quiet, clipped, noise or a tone, or if the local speech recogniser hears different words than the script (word error rate above 25%, `--max-wer`). A rejected clip is regenerated (`--retries`, default 2); if it keeps failing, nothing is saved for that scene and the script exits with the scene numbers to fix. Results go to `audio/tts_report.json`. With faster-whisper installed this runs automatically (`--verify on` makes it mandatory); without it only the signal checks run and the report says intelligibility was not proven, so tell the user. Never deliver a video whose narration was not validated without saying so. To check any audio by hand (for example the user's own recording): `python scripts/voicecheck.py take.m4a --text "what it should say" --language pt`.

**Realtime provider (experimental).** `openai-realtime` streams audio over a WebSocket. The script refuses the result if the connection drops, stalls (timeouts), returns no or incomplete audio, ends with any status other than completed, sends a different audio format, or the model says other words than the script; nothing partial is saved. If the model keeps paraphrasing, `--accept-spoken` keeps the audio but takes the captions from what was really said (and stores it as `spoken_text`); tell the user the wording changed. It stays experimental until it has been tested with a real key: the stable providers are not affected by it.

**Own voice / presenter video.** Transcribe to get word timings:

```bash
python scripts/transcribe.py take.m4a words.json --language pt            # free, local (pip install faster-whisper)
python scripts/transcribe.py take.m4a words.json --api openai --language pt  # if local install fails
```

Read the transcript and fix misheard names and numbers in `words.json`. Then put the words in the spec as `"words"` and the file as `"narration"` (voice only) or `"background_video"` (presenter). Write each scene's `text` as the part of the transcript it covers; the renderer splits the timeline by word count, so scene texts must follow the transcript in order.

## 5. Render

```bash
python scripts/render.py spec.json preview.png --sheet       # 1 frame per scene, takes seconds
python scripts/render.py spec.json reel.mp4                  # final video
python scripts/render.py spec.json draft.mp4 --fps 15        # faster draft for long videos
python scripts/render.py spec.json frame.png --still 4.2     # inspect one moment
python scripts/render.py spec.json --lint                    # quality warnings only
```

Every render prints **quality warnings** (text too long, element in the caption or top UI zone, scene with nothing new, repeated layout, weak hook, missing CTA, low-contrast palette, length off target). Fix them in the spec unless you have a reason not to, and say which you left.

Export standard (built in, don't change without a reason): 9:16, 1080x1920, H.264 High yuv420p, 30 fps, AAC 48 kHz stereo 256 kbps nominal (ffmpeg's AAC encoder averages less on simple audio, so 256 keeps real files at or above the 192 kbps minimum), captions inside the safe zone. Audio: music is ducked automatically under the voice; the mix is normalised in two passes to -14 LUFS / -1.5 dBTP, then **measured again on the exported file** and corrected once if needed. A background video without an audio track is fine (it is skipped). If the narration is longer than the presenter video, the last frame is held and a warning tells you to trim. `render.py` writes `reel.mp4.render.json` with what was intended (speech windows, music, dark theme, the narration text) for `check.py`. A spec that still contains guide placeholders such as `[X]` is refused. Transitions per style: paper uses a torn-paper sweep, 3D a zoom-through crossfade, presenter a punch-in cut (crossfade into and out of cutaways).

Always look at the contact sheet yourself before the full render: check that text fits, nothing overlaps the captions, colours are readable, and no layout repeats back to back. Fix the spec and re-render the sheet; it is cheap.

## 6. Quality control (before delivering)

Run the file check, then review what a script can't judge:

```bash
python scripts/check.py reel.mp4 --frames 6      # format, black/frozen frames, dead air, loudness, clipping, narration
```

It writes `reel.mp4.check.json` with every measurement and each finding's severity (critical, error, warning, info), the value found, the value expected and a recommendation. Besides the format (H.264 High, yuv420p, 30 fps, AAC 48 kHz stereo, bitrate) it decodes the audio track: an empty, corrupted or far too quiet track is an error, and when the video has narration it **listens to the final file** and compares it with the script, so a file is never passed just because it has an audio track. Pauses between sentences, intended pauses (`intended_pauses` in the spec) and dark themes are reported as info, not defects. A video with no narration (music only, or no audio at all) still passes.

1. **Format and audio**: status PASS or PASS_WITH_WARNINGS; fix every error and re-render (a CRITICAL file is corrupt: re-render it). An export that ffmpeg finished is not a pass by itself.
2. **Hook** visible and spoken within 1.5 s.
3. **Pacing**: no scene over 5 s without a new element; no frozen stretch.
4. **Sync**: items, bars and compare sides appear on the word that names them (`cue`); captions match the voice.
5. **Phone legibility**: look at the saved frames at small size; titles readable at a glance, captions 1–3 words, nothing under the app buttons.
6. **Animation quality**: check frames around 2–3 scene changes (`--still` at cut ± 0.1 s): no empty frames, no element popping in half-drawn, no jump cuts mid-word.
7. **Visual consistency**: one theme, font and caption style from start to end.
8. **Audio**: voice clear, no clipping, music (if any) well under the voice, no cut-off words at scene ends.
9. **Length** within ±5 s of the brief and **one** clear call to action at the end.

## 7. Deliver

Give the user the MP4 and the contact sheet, plus a ready caption for the post (one line hook + 3–5 hashtags). Mention what they can tweak in one line (theme, voice, length). Keep `spec.json` so later edits are a quick re-render.

## Safety

- API keys only from environment variables; never ask for them in chat, never print or save them in files or specs.
- The scripts call only: the chosen voice API, the Google Fonts GitHub repo (fonts, once), this skill's GitHub folder (download), and Hugging Face once for the local speech-recognition model (faster-whisper). Details and licences in `references/safety-and-licenses.md`.
- Don't put personal data of third parties in videos without consent, and don't clone or imitate a real person's voice without their permission.

## Limits to state honestly

- The 3D look is stylised (extruded shapes, soft light), not cinematic 3D characters.
- Rendering is about 1–2x the video length on a normal computer.
- Background music is optional and must be royalty-free; the user supplies the file (`"music"` in the spec).
- Using client logos, photos or voices requires the user's rights to them.
