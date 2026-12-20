#!/usr/bin/env python3
"""Final-file QA for a rendered reel. Run after render.py, before delivering.

Usage:
  python check.py reel.mp4                 # reads reel.mp4.render.json (written by render.py) if present
  python check.py reel.mp4 --frames 6      # also save 6 evenly spaced frames to look at
  python check.py reel.mp4 --fps 30 --no-voice

Writes reel.mp4.check.json: status, metrics, and findings with severity + recommendation.
Severity: critical (file unusable), error (breaks the export standard or an obvious defect),
warning (likely problem, judge it), info (measured and fine / intentional).
Exit code: 0 = PASS or PASS_WITH_WARNINGS, 1 = FAIL (errors), 2 = CRITICAL.

The render sidecar tells this script what was INTENDED (speech windows, music-only, dark theme,
intentional pauses), so a pause between sentences or a dark background is not reported as a defect.
"""
import argparse, datetime, json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

STANDARD = {"width": 1080, "height": 1920, "aspect": "9:16", "vcodec": "h264", "pix_fmt": "yuv420p", "fps": 30,
            "profile": "High", "acodec": "aac", "sample_rate": 48000, "channels": 2, "min_audio_bitrate": 192000,
            "target_lufs": -14.0, "lufs_tolerance": 1.0, "max_true_peak": -1.0, "min_lufs_with_voice": -30.0}


def run(cmd, timeout=600):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def ffnull(path, vf=None, af=None):
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-v", "info", "-i", path]
    cmd += (["-vf", vf, "-an"] if vf else []) + (["-af", af, "-vn"] if af else [])
    return run(cmd + ["-f", "null", "-"]).stderr


class Report:
    def __init__(self, path):
        self.path, self.findings, self.metrics = path, [], {}

    def add(self, sev, code, msg, rec="", at=None, found=None, expected=None):
        f = {"severity": sev, "code": code, "message": msg}
        if found is not None:
            f["found"] = found
        if expected is not None:
            f["expected"] = expected
        if at is not None:
            f["at_seconds"] = round(at, 2)
        if rec:
            f["recommendation"] = rec
        self.findings.append(f)

    def status(self):
        sev = {f["severity"] for f in self.findings}
        return "CRITICAL" if "critical" in sev else "FAIL" if "error" in sev else \
            "PASS_WITH_WARNINGS" if "warning" in sev else "PASS"

    def write(self):
        order = {"critical": 0, "error": 1, "warning": 2, "info": 3}
        self.findings.sort(key=lambda f: (order[f["severity"]], f.get("at_seconds", 0)))
        counts = {k: sum(f["severity"] == k for f in self.findings) for k in order}
        out = {"file": os.path.basename(self.path), "checked_at": datetime.datetime.now().isoformat(timespec="seconds"),
               "status": self.status(), "counts": counts, "standard": STANDARD, "metrics": self.metrics,
               "findings": self.findings}
        with open(self.path + ".check.json", "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1)
        return out


def speech_overlap(a, b, windows):
    """Seconds of a silence that fall inside expected speech. Word timings (especially from transcription)
    can be off by a few tenths at sentence edges, so only a substantial overlap counts as dead air."""
    return sum(max(0.0, min(b, e) - max(a, s)) for s, e in windows)


def overlaps(a, b, windows, pad=0.15):
    return any(a < e - pad and b > s + pad for s, e in windows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--frames", type=int, default=0)
    ap.add_argument("--fps", type=float, help="expected frame rate (default: from the render sidecar, else 30)")
    ap.add_argument("--no-voice", action="store_true", help="music/captions only: silence is not an error")
    ap.add_argument("--spec", help="the reel's spec: its scene texts are what the narration must say")
    ap.add_argument("--language", help="narration language for the speech check, e.g. pt")
    ap.add_argument("--no-asr", action="store_true", help="skip speech recognition (signal checks still run)")
    a = ap.parse_args()
    rep = Report(a.video)
    side = {}
    if os.path.exists(a.video + ".render.json"):
        side = json.load(open(a.video + ".render.json", encoding="utf-8"))
        rep.metrics["render_sidecar"] = True
    for w in side.get("warnings", []):  # problems the renderer saw in the inputs (not visible in the file itself)
        if "clipped/distorted" in w:
            rep.add("error", "source_distorted", w, "re-record or regenerate that audio at a lower level, then re-render")
        else:
            rep.add("warning", "render_lint", w, "fix in the spec and re-render, or accept it knowingly")
    exp_fps = a.fps or side.get("fps") or STANDARD["fps"]
    has_voice = side.get("has_voice", not a.no_voice) and not a.no_voice
    speech = side.get("speech_windows", [])
    pauses = side.get("intended_pauses", [])

    # 0. readable at all?
    if not os.path.exists(a.video) or os.path.getsize(a.video) == 0:
        rep.add("critical", "missing_file", "file missing or empty", "re-render")
        return finish(rep)
    pr = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", a.video])
    try:
        info = json.loads(pr.stdout)
        dur = float(info["format"]["duration"])
    except (ValueError, KeyError):
        rep.add("critical", "unreadable", "not a readable video file: " + (pr.stderr.strip()[:200] or "no format data"),
                "the file is corrupt or incomplete; re-render it")
        return finish(rep)
    dec = run(["ffmpeg", "-v", "error", "-i", a.video, "-f", "null", "-"]).stderr.strip().splitlines()
    if dec:
        rep.add("critical" if len(dec) > 20 else "error", "decode_errors", f"{len(dec)} decoding errors, e.g. {dec[0][:120]}",
                "file is damaged (interrupted render or copy); re-render or re-copy it")
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    au = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    rep.metrics["duration"] = round(dur, 3)

    # 1. export standard
    if not v:
        rep.add("critical", "no_video", "no video stream", "re-render")
        return finish(rep)
    num, den = map(int, v["avg_frame_rate"].split("/"))
    fps = num / den if den else 0
    rep.metrics.update({"width": v["width"], "height": v["height"], "video_codec": v["codec_name"], "profile": v.get("profile"),
                        "pix_fmt": v.get("pix_fmt"), "fps": round(fps, 3)})
    if (v["width"], v["height"]) != (STANDARD["width"], STANDARD["height"]):
        rep.add("error", "resolution", f"{v['width']}x{v['height']}, expected 1080x1920 (9:16)", "re-render with render.py defaults",
                found=f"{v['width']}x{v['height']}", expected="1080x1920")
    if v["codec_name"] != STANDARD["vcodec"]:
        rep.add("error", "video_codec", f"video codec {v['codec_name']}, expected H.264", "re-encode with libx264",
                found=v["codec_name"], expected="h264")
    elif v.get("profile") != STANDARD["profile"]:
        rep.add("error", "h264_profile", f"H.264 profile {v.get('profile')}, expected High",
                "re-encode with -profile:v high (render.py does)", found=v.get("profile"), expected="High")
    if v.get("pix_fmt") != STANDARD["pix_fmt"]:
        rep.add("error", "pix_fmt", f"pixel format {v.get('pix_fmt')}, expected yuv420p", "re-encode with -pix_fmt yuv420p (phones need it)",
                found=v.get("pix_fmt"), expected="yuv420p")
    if abs(fps - exp_fps) > 0.05:
        rep.add("error", "fps", f"{fps:.2f} fps, expected {exp_fps:g}", f"re-render with --fps {exp_fps:g}",
                found=round(fps, 3), expected=exp_fps)
    audio_ok = silent_track = False
    if not au:
        rep.add("error", "no_audio", "no audio stream", "export with an AAC track (render.py always adds one)",
                found="none", expected="AAC stereo 48 kHz")
    else:
        sr, ch = int(au.get("sample_rate", 0)), int(au.get("channels", 0))
        br = int(au.get("bit_rate", 0) or 0)
        rep.metrics.update({"audio_codec": au["codec_name"], "sample_rate": sr, "channels": ch, "audio_bitrate": br,
                            "audio_bitrate_target": side.get("audio_bitrate_target")})
        if au["codec_name"] != STANDARD["acodec"]:
            rep.add("error", "audio_codec", f"audio codec {au['codec_name']}, expected AAC", "re-encode audio with -c:a aac",
                    found=au["codec_name"], expected="aac")
        if sr != STANDARD["sample_rate"]:
            rep.add("error", "sample_rate", f"{sr} Hz, expected 48000 Hz", "re-encode audio with -ar 48000", found=sr, expected=48000)
        if ch != STANDARD["channels"]:
            rep.add("error", "channels", f"{ch} channel(s), expected stereo", "re-encode audio with -ac 2", found=ch, expected=2)
        # the audio track must really contain decodable audio, not just exist
        adec = subprocess.run(["ffmpeg", "-v", "error", "-i", a.video, "-map", "0:a:0", "-f", "f32le", "-ac", "1", "-ar", "8000", "-"],
                              capture_output=True, timeout=600)
        nsamp = len(adec.stdout) // 4
        aerr = [l for l in adec.stderr.decode(errors="ignore").strip().splitlines() if l]
        adur = float(au.get("duration", 0) or 0)
        rep.metrics.update({"audio_duration": round(adur, 3), "audio_decode_errors": len(aerr)})
        if aerr:
            rep.add("error", "audio_decode_errors", f"{len(aerr)} audio decoding errors, e.g. {aerr[0][:120]}",
                    "the audio track is corrupted; re-render (check the narration files first)", found=len(aerr), expected=0)
        if adur < 0.1 or nsamp < 800:
            rep.add("error", "empty_audio_track", "the audio track exists but holds no audio",
                    "re-render: the mix produced nothing (check the narration/music files)",
                    found=f"{adur:.2f}s", expected=f"{dur:.2f}s")
        elif adur < dur - 0.5:
            rep.add("warning", "short_audio_track", f"audio track ends at {adur:.1f}s, video at {dur:.1f}s",
                    "the end of the video is mute; check the mix", found=round(adur, 2), expected=round(dur, 2))
        else:
            audio_ok = True
        # nominal bitrate: what render.py asked the encoder for (sidecar); measured: what the file averages.
        # ffmpeg's AAC encoder spends fewer bits on simple or quiet passages, so the measured average of a
        # correct export varies with the content; a clearly lower figure means a lower export setting.
        tgt = side.get("audio_bitrate_target")
        if tgt is not None and tgt < STANDARD["min_audio_bitrate"]:
            rep.add("error", "audio_bitrate", f"exported at {tgt // 1000} kbps, minimum 192 kbps",
                    "re-render with render.py defaults", found=tgt, expected=f">= {STANDARD['min_audio_bitrate']}")
    if dur < 5 or dur > 180:
        rep.add("warning", "duration", f"{dur:.1f}s is outside 5-180s", "Reels/TikTok/Shorts work best at 15-60s")
    if side.get("duration") and abs(side["duration"] - dur) > 0.5:
        rep.add("warning", "duration_mismatch", f"file is {dur:.1f}s but the render planned {side['duration']:.1f}s",
                "an input ended early or was cut; check the end of the video")

    # 2. black frames: true black only (pix_th 0.03); dark themes are not black
    log = ffnull(a.video, vf="blackdetect=d=0.15:pix_th=0.03:pic_th=0.98")
    for m in re.finditer(r"black_start:([\d.]+) black_end:([\d.]+)", log):
        s0, e0 = float(m.group(1)), float(m.group(2))
        sev = "info" if side.get("dark_theme") and e0 - s0 < 0.5 else "error"
        rep.add(sev, "black_frames", f"black frames {s0:.2f}-{e0:.2f}s", "an empty frame slipped in (missing video or scene); re-render", s0)

    # 3. frozen picture
    log = ffnull(a.video, vf="freezedetect=n=0.001:d=3")
    for m in re.finditer(r"freeze_start: ([\d.]+)", log):
        st = float(m.group(1))
        rep.add("warning", "frozen", f"picture static for 3s+ from {st:.2f}s",
                "add an element, a counter or a zoom, or shorten the scene", st)

    if au:
        # 4. silence: an error only inside speech windows (dead air); pauses between sentences are info
        log = ffnull(a.video, af="silencedetect=noise=-50dB:d=0.8")
        starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", log)]
        ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
        sil = [(max(0, s0), ends[k] if k < len(ends) else dur) for k, s0 in enumerate(starts)]
        rep.metrics["silences"] = [[round(x, 2), round(y, 2)] for x, y in sil]
        for s0, e0 in sil:
            length = e0 - s0
            if s0 <= 0.05 and length >= dur - 0.2:
                silent_track = True
                rep.add("info" if not has_voice else "error", "silent_track", "audio track is completely silent",
                        "" if not has_voice else "narration did not reach the mix; check the audio files", 0)
            elif overlaps(s0, e0, pauses, 0):
                rep.add("info", "intended_pause", f"intended pause {s0:.2f}-{e0:.2f}s", "", s0)
            elif has_voice and speech and speech_overlap(s0, e0, speech) >= 0.5:
                rep.add("error", "dead_air", f"silence {length:.1f}s while speech was expected ({s0:.2f}-{e0:.2f}s)",
                        "audio of that scene is missing or cut; regenerate it", s0)
            elif has_voice and length >= 1.5 and e0 < dur - 0.3:
                rep.add("warning", "long_pause", f"pause of {length:.1f}s at {s0:.2f}s",
                        "trim it or mark it in the spec's intended_pauses if it is deliberate", s0)
            else:
                rep.add("info", "pause", f"pause {length:.1f}s at {s0:.2f}s", "", s0)
        # 5. loudness, true peak, clipping
        log = ffnull(a.video, af="ebur128=peak=true")
        i_m = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", log)
        tp_m = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", log)
        lufs = float(i_m[-1]) if i_m and i_m[-1] != "-inf" else None
        tp = float(tp_m[-1]) if tp_m and tp_m[-1] != "-inf" else None
        rep.metrics.update({"integrated_lufs": lufs, "true_peak_dbtp": tp})
        if lufs is not None and lufs > -70:
            diff = lufs - STANDARD["target_lufs"]
            if abs(diff) > 3:
                rep.add("error", "loudness", f"{lufs:.1f} LUFS (target -14 ±1)", f"{'lower' if diff > 0 else 'raise'} the level by {abs(diff):.1f} dB")
            elif abs(diff) > STANDARD["lufs_tolerance"]:
                rep.add("warning", "loudness", f"{lufs:.1f} LUFS (target -14 ±1)", f"adjust by {-diff:+.1f} dB")
            else:
                rep.add("info", "loudness", f"{lufs:.1f} LUFS, on target")
        if has_voice and lufs is not None and -70 < lufs < STANDARD["min_lufs_with_voice"]:
            rep.add("error", "too_quiet", f"{lufs:.1f} LUFS: narration far too quiet to follow on a phone",
                    "the voice reached the mix almost silent; check the narration files and re-render",
                    found=lufs, expected=f">= {STANDARD['min_lufs_with_voice']} (target -14)")
        br = rep.metrics.get("audio_bitrate") or 0
        if audio_ok and not silent_track and br:
            if br < 0.75 * STANDARD["min_audio_bitrate"]:
                rep.add("error", "audio_bitrate", f"audio averages {br // 1000} kbps: exported below the 192 kbps minimum",
                        "re-render with render.py defaults (AAC 256 kbps nominal)", found=br, expected=f">= {STANDARD['min_audio_bitrate']}")
            elif br < STANDARD["min_audio_bitrate"]:
                rep.add("warning", "audio_bitrate", f"audio averages {br // 1000} kbps (nominal minimum 192)",
                        "usually simple or sparse audio where the encoder needs fewer bits; re-render with defaults if the export setting was lowered",
                        found=br, expected=f">= {STANDARD['min_audio_bitrate']}")
            else:
                rep.add("info", "audio_bitrate", f"audio averages {br // 1000} kbps", found=br, expected=f">= {STANDARD['min_audio_bitrate']}")
        if tp is not None:
            if tp > 0:
                rep.add("error", "true_peak", f"true peak {tp:+.1f} dBTP: clipping", "lower the gain or use a limiter (render.py does)")
            elif tp > STANDARD["max_true_peak"]:
                rep.add("warning", "true_peak", f"true peak {tp:.1f} dBTP (max -1)", "apply a limiter to leave headroom for AAC re-encoding by the apps")
        st = ffnull(a.video, af="astats=measure_overall=Peak_level+Peak_count+Flat_factor:measure_perchannel=none")
        pk = re.findall(r"Peak level dB:\s+(-?[\d.]+|-inf)", st)
        pc = re.findall(r"Peak count:\s+([\d.]+)", st)
        ff = re.findall(r"Flat factor:\s+([\d.]+)", st)
        if pk and pk[-1] != "-inf":
            peak, count = float(pk[-1]), float(pc[-1]) if pc else 0
            flat = float(ff[-1]) if ff else 0
            rep.metrics.update({"sample_peak_dbfs": peak, "samples_at_peak": count, "flat_factor": flat})
            if peak > -0.1 and count > 20:  # a few samples at a normalised peak are not clipping
                rep.add("error", "clipping", f"{int(count)} samples stuck at full scale (flat factor {flat:.1f})",
                        "the source audio is distorted; lower its level before mixing or regenerate it")

        # 6. narration really audible and intelligible (not just "an audio track exists")
        if has_voice and audio_ok and not silent_track:
            import voicecheck
            text = side.get("narration_text")
            if a.spec:
                sp = json.load(open(a.spec, encoding="utf-8"))
                text = " ".join(sc.get("spoken_text") or sc.get("say") or sc.get("text", "") for sc in sp["scenes"]).strip() or text
            lang = a.language or side.get("language")
            if a.no_asr:
                text = None
            vr = voicecheck.verify(a.video, text, lang, always_asr=True)
            chk = vr["checks"]
            rep.metrics["voice"] = {k: v.get("value") for k, v in chk.items()}
            sig_fail = [r for r in vr["reasons"] if "intelligible" not in r and "recogniser" not in r]
            heard_ok = chk.get("word_error_rate", {}).get("ok")
            if sig_fail and heard_ok:
                rep.add("warning", "voice_signal", "narration is intelligible, but the mix deviates from a clean voice: "
                        + "; ".join(sig_fail), "listen once; usually loud music or effects under the voice",
                        found={k: v["value"] for k, v in chk.items() if not v.get("ok", True)},
                        expected={k: v["expected"] for k, v in chk.items() if not v.get("ok", True)})
            if sig_fail and not heard_ok:
                heard = chk.get("word_error_rate", {}).get("value")
                rep.add("error", "voice_signal", "the audio does not look like a clean voice: " + "; ".join(sig_fail)
                        + (f"; speech recognition: word error rate {heard:.0%}" if heard is not None else ""),
                        "listen to the narration files; regenerate any that are noise, tones, clipped or truncated",
                        found={k: v["value"] for k, v in chk.items() if not v.get("ok", True)},
                        expected={k: v["expected"] for k, v in chk.items() if not v.get("ok", True)})
            elif text is None:
                rep.add("info", "voice_signal", "voice signal looks like speech (no script given, so words not compared)")
            elif vr["status"] == "unverified":
                rep.add("warning", "narration_unverified", "speech recogniser not installed: intelligibility not proven",
                        "pip install faster-whisper and run check.py again")
            elif not heard_ok:
                w = chk.get("word_error_rate", {}).get("value")
                rep.add("error", "narration_unintelligible",
                        f"the narration in the file does not match the script (word error rate {w:.0%})",
                        "listen to it; regenerate the narration (or fix the script text) and re-render",
                        found={"wer": w, "heard": chk.get("recognised_text", {}).get("value", "")[:300]},
                        expected={"wer": "<= 0.25", "script": text[:300]})
            else:
                rep.add("info", "narration_intelligible",
                        f"narration recognised in the final file (word error rate {chk['word_error_rate']['value']:.0%})",
                        found=chk["word_error_rate"]["value"], expected="<= 0.25")

    # 7. frames to look at
    if a.frames:
        base = os.path.splitext(a.video)[0]
        rep.metrics["frames"] = []
        for k in range(a.frames):
            t = dur * (k + 0.5) / a.frames
            fp = f"{base}_check_{k + 1:02d}.png"
            run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", a.video, "-frames:v", "1", "-vf", "scale=540:960", fp])
            rep.metrics["frames"].append(fp)
    return finish(rep)


def finish(rep):
    out = rep.write()
    print(f"{out['status']}  ({rep.path})")
    for f in out["findings"]:
        if f["severity"] != "info":
            at = f" @{f['at_seconds']}s" if "at_seconds" in f else ""
            print(f"  [{f['severity']}] {f['message']}{at}" + (f" -> {f['recommendation']}" if f.get("recommendation") else ""))
    m = out["metrics"]
    if "width" in m:
        print(f"  {m.get('width')}x{m.get('height')} {m.get('video_codec')} {m.get('fps')} fps | "
              f"{m.get('audio_codec')} {m.get('sample_rate')} Hz {m.get('channels')} ch | "
              f"{m.get('integrated_lufs')} LUFS, TP {m.get('true_peak_dbtp')} dBTP")
    print(f"  report: {rep.path}.check.json")
    sys.exit({"PASS": 0, "PASS_WITH_WARNINGS": 0, "FAIL": 1, "CRITICAL": 2}[out["status"]])


if __name__ == "__main__":
    main()
