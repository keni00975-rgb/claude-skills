---
name: animated-reels
description: Creates finished vertical animated videos (Reels, TikTok, Shorts; 1080x1920 MP4) from a topic or idea, with script, narration, word-by-word captions and motion graphics, in three looks: paper cut-out, soft 3D, or the user talking to camera with captions and pop-up graphics. Use whenever someone wants a reel, short, TikTok, explainer or animated vertical video, even if they only say "make a video about X", "turn this post into a reel" or "add captions to my talking video". Not for editing long horizontal videos or generating realistic AI footage.
---

# Animated Reels

Turn an idea into a ready-to-post vertical video. You write the script, pick the scenes, generate (or receive) the voice, and render the MP4 with the bundled scripts. Everything runs locally with Python, Pillow, numpy and ffmpeg: no paid video tool, no watermark.

Reply in the user's language. Assume the user may not program: you run every command, and you only ask them for what needs their account (an API key set in their environment, a recording of their voice, a video file).

## 0. Get the scripts

The renderer lives in `scripts/` next to this file. If that folder is missing (some installs keep only SKILL.md), download it once:

```bash
mkdir -p reels/scripts && cd reels
for f in render.py tts.py transcribe.py; do
  curl -fsSL -o scripts/$f https://raw.githubusercontent.com/keni00975-rgb/skills/main/animated-reels/scripts/$f
done
pip install pillow numpy >/dev/null   # ffmpeg must be on PATH
```

Also fetch `references/spec.md`, `references/script-guide.md` and `references/scene-recipes.md` from the same folder when they are not present and you need them. Read `references/spec.md` before writing your first spec.

## 1. Brief (one short message, then go)

Collect only what changes the video. Use sensible defaults for anything the user didn't say and state them in one line.

| Item | Default |
|---|---|
| Topic and goal (teach, sell, grow followers) | from the request |
| Look: `paper`, `3d` or `presenter` | `paper` for stories/lifestyle, `3d` for tech/data/money, `presenter` only if they send a video of themselves |
| Length | 30–45 s (about 80–110 spoken words) |
| Voice | see step 3 |
| Theme (colours) | paper `kraft`, 3d `candy` |
| Call to action | "follow for more" style ending |

If the user's own brand colours are known, pass them via `colors` in the spec instead of a preset theme.

## 2. Script and storyboard

Read `references/script-guide.md`. In short:

- **Hook in the first 1.5 s**: a bold claim, a number, or a question. Never start with "Hi, today I'll talk about".
- **One idea per scene**, 2–5 s each, 6–10 scenes. A new visual at least every 3 s keeps retention.
- **Spoken text and on-screen text differ**: the narration says the full sentence; the screen shows 2–6 key words. Captions already show the speech, so layouts carry the *idea*, not a transcript.
- **Pay off the hook** before the end, then a single call to action.

Show the user the script as a numbered table (scene, narration, what appears on screen) and ask for a quick OK before spending money on voice. If they already approved the idea and asked you to just make it, skip the wait.

Pick a layout per scene from `references/scene-recipes.md` (hook, stat, bullets, compare, steps, bars, icon, quote, cta, image; presenter overlays: title, badge, lower_third, none). Vary layouts: never the same one twice in a row.

## 3. Voice

Offer the options that fit, with the cost in plain words:

| Option | Cost | Timing for captions | Command |
|---|---|---|---|
| ElevenLabs | paid per character (free tier is small and non-commercial) | exact, per word | `python scripts/tts.py spec.json --provider elevenlabs --voice <voice_id> --language pt` |
| OpenAI TTS (`gpt-4o-mini-tts`) | a few cents per minute | estimated (or run transcribe.py) | `python scripts/tts.py spec.json --provider openai --voice coral --style "warm, upbeat, Brazilian Portuguese"` |
| Edge voices (Microsoft, unofficial, free) | free, for drafts and personal use | exact, per word | `pip install edge-tts` then `--provider edge --voice pt-BR-AntonioNeural` |
| User's own voice | free | exact via transcription | user records one take; see below |
| No voice (music + captions only) | free | estimated from reading speed | skip this step |

API keys come only from environment variables (`ELEVENLABS_API_KEY`, `OPENAI_API_KEY`). Never ask the user to paste a key into the chat; tell them where to set it instead. If a key is missing, fall back to a free option and say so.

`tts.py` writes `audio/sNN.mp3` per scene and adds `audio` and `words` to each scene in the spec. Use `--only 3 5` to redo single scenes.

**Own voice / presenter video.** Transcribe to get word timings:

```bash
python scripts/transcribe.py take.m4a words.json --language pt            # free, local (pip install faster-whisper)
python scripts/transcribe.py take.m4a words.json --api openai --language pt  # if local install fails
```

Read the transcript and fix misheard names and numbers in `words.json`. Then put the words in the spec as `"words"` and the file as `"narration"` (voice only) or `"background_video"` (presenter). Write each scene's `text` as the part of the transcript it covers; the renderer splits the timeline by word count, so scene texts must follow the transcript in order.

## 4. Render

```bash
python scripts/render.py spec.json preview.png --sheet       # 1 frame per scene, takes seconds
python scripts/render.py spec.json reel.mp4                  # final video
python scripts/render.py spec.json draft.mp4 --fps 15        # faster draft for long videos
python scripts/render.py spec.json frame.png --still 4.2     # inspect one moment
```

Always look at the contact sheet yourself before the full render: check that text fits, nothing overlaps the captions, colours are readable, and no layout repeats back to back. Fix the spec and re-render the sheet; it is cheap.

## 5. Pacing review (before delivering)

Check the final video against this list and fix what fails:

1. Hook visible and spoken within 1.5 s.
2. No scene longer than 5 s without a new element appearing (split it or add items with `cue`).
3. List items, bars and compare sides appear when the narration mentions them (`cue` words, see spec.md).
4. Captions are 1–3 words at a time and never cover the main graphic.
5. Total length matches the brief; trim filler words from the narration rather than speeding the voice past 1.1x.
6. Final scene has one clear call to action.

Extract a few frames (`ffmpeg -ss <t> -i reel.mp4 -frames:v 1 f.png`) to verify motion moments, not just the sheet.

## 6. Deliver

Give the user the MP4 and the contact sheet, plus a ready caption for the post (one line hook + 3–5 hashtags). Mention what they can tweak in one line (theme, voice, length). Keep `spec.json` so later edits are a quick re-render.

## Limits to state honestly

- The 3D look is stylised (extruded shapes, soft light), not cinematic 3D characters.
- Rendering is about 1–2x the video length on a normal computer.
- Background music is optional and must be royalty-free; the user supplies the file (`"music"` in the spec).
- Using client logos, photos or voices requires the user's rights to them.
