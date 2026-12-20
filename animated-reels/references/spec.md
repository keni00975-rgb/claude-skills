# Spec format (spec.json)

One JSON file describes the whole reel. Paths are relative to the spec file.

```json
{
  "style": "paper",              // "paper" | "3d" | "presenter"
  "theme": "kraft",              // paper: kraft, ivory, pastel | 3d: candy, midnight, mint
  "colors": {"accents": ["#E63946", "#457B9D", "#F4A261", "#2A9D8F"]},   // optional overrides
  "title_font": "black",         // "black" (bold sans) or "serif" (editorial)
  "captions": {"enabled": true, "mode": "karaoke", "max_words": 3, "uppercase": true, "size": 78},
  "music": "music.mp3",          // optional, royalty-free, looped, ducked under the voice
  "music_volume": 0.22,          // level between sentences; "ducking": false turns ducking off
  "intended_pauses": [[12.0, 13.5]],  // optional: deliberate silences (seconds) so check.py doesn't flag them
  "language": "pt",              // narration language for the speech check (tts.py also stores it under "voice")
  "fps": 30,
  "scenes": [
    {"layout": "hook", "text": "Narration for this scene.", "data": {"title": "On-screen words"}}
  ]
}
```

`"target_seconds": 40` makes the renderer warn when the length is off by more than 5 s. `"transitions": false` turns off the style transitions.

**Custom palette**: either keep a preset and override some keys, `"colors": {"accents": [...]}`, or pass a full dict as `"theme": {"bg": "#...", "ink": "#...", ...}` (missing keys come from the style's default). The renderer checks contrast (text on cards 4.5:1, captions 4.5:1, highlighted word 3:1, accents on cards 2:1) and prints a warning instead of failing.

Theme keys you can override in `colors`: `bg`, `bg2`, `ink` (text), `surface` (cards), `accents` (list of 4), `cap_fg`, `cap_hl` (highlighted word), `cap_stroke`.

Caption modes: `karaoke` (chunk shown, spoken word highlighted), `pop` (words appear as spoken), `block` (chunk on a dark box). `"enabled": false` hides captions.

## Scene fields

| Field | Meaning |
|---|---|
| `layout` | one of the layouts below |
| `text` | narration sent to the voice (and used for caption timing) |
| `say` | optional: what the voice reads if it must differ from `text` (e.g. "R$ 50" → "cinquenta reais") |
| `data` | layout content |
| `duration` | seconds; normally leave it out (taken from the audio, or estimated at 2.6 words/s) |
| `audio`, `words` | filled in by tts.py |
| `spoken_text` | filled in by tts.py only with `--accept-spoken`: what the voice really said when it differs from `text` (captions follow it) |
| `zoom` | presenter only: punch-in factor (default alternates 1.0 / 1.12) |

Presenter-only top level: `"background_video": "talk.mp4"`, `"words": [...]` from transcribe.py, `"cutaway_style": "3d"|"paper"` (look of full-screen graphic scenes). Voice-only own recording: `"narration": "take.mp3"` plus `"words"`.

## Layouts

Keep on-screen text short: titles ≤ 7 words, items ≤ 5 words.

| Layout | `data` | Notes |
|---|---|---|
| `hook` | `title`, `kicker` (small label), `icon` | lines pop in one by one |
| `stat` | `value`, `from`, `prefix`, `suffix`, `decimals`, `label`, `icon` | number counts up; `decimal_sep`/`thousand_sep` default to `,`/`.` (pt-BR) |
| `bullets` | `title`, `items`: list of strings or `{text, icon, cue}` | max 5 |
| `compare` | `title`, `left`/`right`: `{title, items, icon, color, cue}` | left uses ✗, right uses ✓ by default |
| `steps` | `title`, `steps`: strings or `{text, cue}` | numbered timeline, max 5 |
| `bars` | `title`, `bars`: `{label, value, display, color, cue}` | bars grow; `display` is the label shown on top |
| `icon` | `icon`, `title`, `text`, `color` | one big idea |
| `quote` | `text`, `author` | |
| `cta` | `title`, `button`, `icon` | button pulses |
| `image` | `src`, `caption` | user's photo/product; paper style adds a tilted print frame |
| `title` | `title`, `color` | presenter overlay: headline pill at the top |
| `badge` | `icon`, `title` | presenter overlay near the top |
| `lower_third` | `title`, `subtitle` | presenter overlay just above captions |
| `none` | — | presenter: video + captions only |

In `presenter`, any non-overlay layout becomes a full-screen cutaway (the video is hidden, the voice continues). Use 1–3 cutaways per video for numbers and lists.

**Icons** (vector, no emoji): check, x, arrow, star, heart, coin, clock, bulb, chart, user, alert, play, target, chat, calendar, lock, search, home, plus, quote, and `num:1`…`num:9`. Unknown names render as a plain dot.

## Syncing elements to the voice

Items appear evenly through the scene by default. To make one appear exactly when a word is spoken, give it `"cue": "word"` (matches the start of a spoken word, case-insensitive) or a fixed `"at": seconds` from the scene start. Cues need word timings (ElevenLabs, Edge, transcription); with estimated timings they are approximate.

## Safe zones

The frame is 1080x1920. Graphics stay between y≈250 and y≈1330; captions sit at y≈1470. The bottom ~420 px and the right edge are covered by the app's buttons, so the renderer keeps content out of them.
