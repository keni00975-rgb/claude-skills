# Roadmap (planned, not implemented)

These items are ideas approved for later versions. Nothing below exists in the scripts yet; do not tell users these features are available.

## v1.3 — Smart silence removal (presenter style)
- Detect long pauses, hesitations and dead air in the presenter's recording (word timings + audio level).
- Remove them automatically, keeping a short natural breath so speech doesn't sound chopped.
- Keep everything in sync after each cut: audio, captions, cutaways, graphics and music.
- Avoid abrupt cuts: tiny audio crossfades and a punch-in or cutaway to hide jump cuts.
- Report what was removed (time ranges) so the user can restore any cut.

### Also in v1.3 — Anticipation in the animations
- Before an element moves, it makes a small opposite movement (pulls back or squashes slightly, about 0.1 s), then goes: the motion feels intentional instead of mechanical.
- Applied to entrances, exits and moving elements in all three styles; subtle by default so text stays readable.
- Keeps the existing ease-out, ease-in-out and overshoot; anticipation only adds the wind-up before them.

## v1.4 — Custom covers
- Generate a cover (thumbnail) automatically for each reel.
- Build its visuals from the video's own content: hook title, key icon or frame, palette.
- Export in the formats the social networks ask for (9:16 cover, plus a 1:1 / 4:5 grid crop when requested).

## v1.5 — Batch production
- Queue of several reels produced from one list of topics or scripts.
- Cost control: estimated and actual voice characters per video, with a limit the user sets.
- Resume interrupted tasks without redoing finished videos or paying again for voice already generated.
- Individual report per video (render sidecar + `check.py` JSON + voice validation).
- Per-video failure handling: one failed video is reported and skipped; the rest of the batch continues.
