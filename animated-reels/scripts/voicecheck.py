#!/usr/bin/env python3
"""Is this audio a usable narration? Signal checks + (optional) speech recognition against the script.

Usage:
  python voicecheck.py narration.mp3 --text "the script line" --language pt
  python voicecheck.py final.mp4 --spec spec.json --language pt        # whole video vs all scene texts

Verdict (JSON on stdout):
  status  "pass" | "fail" | "unverified" (signal looks like speech but no recogniser installed)
  checks  every measurement with its expected range
  reasons why it failed
Exit code 0 = pass, 1 = fail, 3 = unverified.

Signal checks catch: empty/truncated files, digital silence, very quiet audio, hard clipping,
noise or tones instead of a voice (spectral flatness, syllable-rate modulation, speech band).
Recognition (local faster-whisper) catches: unintelligible or wrong words. It is the real proof
that a person would understand the narration; the signal checks alone are not.
"""
import argparse, json, re, subprocess, sys, unicodedata

import numpy as np

SR = 16000


def decode(path):
    # Decode with the file's own channel count and average the channels ourselves: ffmpeg's -ac 1 downmix
    # adds stereo channels at +3 dB (a correctly limited file would look clipped) and its mono->stereo upmix
    # lowers the level by 3 dB, so neither gives true sample values.
    pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels",
                         "-of", "csv=p=0", path], capture_output=True, text=True)
    try:
        ch = int(pr.stdout.strip().split()[0])
    except (ValueError, IndexError):
        return None, "no readable audio stream"
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True)
    if r.returncode or not r.stdout:
        return None, (r.stderr.decode(errors="ignore").strip() or "no audio samples")[:200]
    x = np.frombuffer(r.stdout, dtype=np.float32)
    x = x[: len(x) // ch * ch].reshape(-1, ch).mean(axis=1)
    return x.copy(), None


def signal_checks(x):
    """Cheap measurements that separate a voice from silence, noise, tones and clipping."""
    out = {}
    out["duration_s"] = round(len(x) / SR, 3)
    if len(x) < SR * 0.3:
        return out
    peak = float(np.max(np.abs(x)))
    out["peak_dbfs"] = round(20 * np.log10(peak + 1e-12), 1)
    frame = int(0.02 * SR)
    n = len(x) // frame
    fr = x[: n * frame].reshape(n, frame)
    rms = np.sqrt(np.mean(fr ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    active = db > max(-50, db.max() - 35)
    out["active_ratio"] = round(float(active.mean()), 3)
    out["active_rms_dbfs"] = round(float(20 * np.log10(np.sqrt(np.mean(fr[active] ** 2)) + 1e-12)), 1) if active.any() else -120.0
    out["clipped_ratio"] = round(float(np.mean(np.abs(x) > 0.995)), 5)
    # spectral flatness of active frames (noise ~1, voice usually < 0.35)
    spec = np.abs(np.fft.rfft(fr[active] * np.hanning(frame), axis=1)) + 1e-9 if active.any() else None
    if spec is not None and len(spec):
        flat = np.exp(np.mean(np.log(spec), axis=1)) / np.mean(spec, axis=1)
        out["spectral_flatness"] = round(float(np.median(flat)), 3)
        freqs = np.fft.rfftfreq(frame, 1 / SR)
        band = (freqs >= 90) & (freqs <= 4000)
        out["speech_band_ratio"] = round(float(np.sum(spec[:, band] ** 2) / np.sum(spec ** 2)), 3)
    # syllable-rate modulation: energy envelope fluctuating at 2-8 Hz
    env = rms - rms.mean()
    if len(env) > 50:
        m = np.abs(np.fft.rfft(env * np.hanning(len(env))))
        mf = np.fft.rfftfreq(len(env), 0.02)
        sel = (mf >= 2) & (mf <= 8)
        tot = (mf > 0.3) & (mf <= 25)
        out["syllabic_modulation"] = round(float(np.sum(m[sel] ** 2) / (np.sum(m[tot] ** 2) + 1e-12)), 3)
    return out


LIMITS = {  # (min, max) for a usable narration
    "duration_s": (0.3, None), "active_ratio": (0.25, None), "active_rms_dbfs": (-38, None),
    "clipped_ratio": (None, 0.002), "spectral_flatness": (None, 0.45), "speech_band_ratio": (0.7, None),
    "syllabic_modulation": (0.25, None),
}
MEANING = {
    "duration_s": "audio is empty or truncated", "active_ratio": "mostly silence",
    "active_rms_dbfs": "far too quiet (or silent)", "clipped_ratio": "hard clipping / distortion",
    "spectral_flatness": "sounds like noise, not a voice", "speech_band_ratio": "energy outside the voice range",
    "syllabic_modulation": "no syllable rhythm: a tone or steady noise, not speech",
}


_PT_U = ("zero um dois tres quatro cinco seis sete oito nove dez onze doze treze catorze quinze dezesseis "
         "dezessete dezoito dezenove").split()
_PT_T = "_ _ vinte trinta quarenta cinquenta sessenta setenta oitenta noventa".split()
_PT_H = "_ cento duzentos trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos".split()
_EN_U = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
         "seventeen eighteen nineteen").split()
_EN_T = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def _pt(n):
    if n < 20:
        return _PT_U[n]
    if n < 100:
        return _PT_T[n // 10] + ("" if n % 10 == 0 else " e " + _PT_U[n % 10])
    if n < 1000:
        return "cem" if n == 100 else _PT_H[n // 100] + ("" if n % 100 == 0 else " e " + _pt(n % 100))
    if n < 1_000_000:
        k, r = divmod(n, 1000)
        head = "mil" if k == 1 else _pt(k) + " mil"
        return head if r == 0 else head + (" e " if r < 100 or r % 100 == 0 else " ") + _pt(r)
    m, r = divmod(n, 1_000_000)
    head = "um milhao" if m == 1 else _pt(m) + " milhoes"
    return head if r == 0 else head + (" e " if r < 100 or r % 100 == 0 else " ") + _pt(r)


def _en(n):
    if n < 20:
        return _EN_U[n]
    if n < 100:
        return _EN_T[n // 10] + ("" if n % 10 == 0 else " " + _EN_U[n % 10])
    if n < 1000:
        return _EN_U[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + _en(n % 100))
    if n < 1_000_000:
        k, r = divmod(n, 1000)
        return _en(k) + " thousand" + ("" if r == 0 else " " + _en(r))
    m, r = divmod(n, 1_000_000)
    return _en(m) + " million" + ("" if r == 0 else " " + _en(r))


def spell_numbers(t, language=None):
    """Write digits as words so "R$ 300" (what a recogniser prints) matches "trezentos reais" (the script).
    Portuguese and English; other languages keep their digits."""
    pt = (language or "pt").startswith("pt")
    cur = "reais" if pt else "dollars"
    pct = "por cento" if pt else "percent"

    def num(m):
        raw = m.group(2)
        if pt:  # 2.600 = two thousand six hundred; 2,5 = two point five (decimals left as two numbers)
            raw = raw.replace(".", "")
        else:
            raw = raw.replace(",", "")
        parts = re.split(r"[.,]", raw)
        try:
            words = " virgula ".join((_pt if pt else _en)(int(x)) for x in parts if x) if pt else \
                " point ".join(_en(int(x)) for x in parts if x)
        except (ValueError, IndexError):
            return m.group(0)
        if m.group(1):
            words += " " + cur
        if m.group(3):
            words += " " + pct
        return " " + words + " "

    if not (language or "pt")[:2] in ("pt", "en"):
        return t
    return re.sub(r"(R\$|US\$|\$)?\s?(\d[\d.,]*\d|\d)(\s?%)?", num, t)


def norm_words(t, language=None):
    t = spell_numbers(t, language)
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", t)


def wer(ref, hyp, language=None):
    r, h = norm_words(ref, language), norm_words(hyp, language)
    if not r:
        return 0.0 if not h else 1.0
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev, d[j] = d[j], cur
    return d[len(h)] / len(r)


def snap_words(text, asr_words, language=None):
    """Captions must show the SCRIPT's words (spelling, numbers, names), with the timings the recogniser
    measured. Aligns the two character streams and gives each script word the time span of its matched
    characters; unmatched words are interpolated between their neighbours."""
    import difflib

    def chars(tok):
        return "".join(norm_words(tok, language))

    merged = []  # rejoin pieces a recogniser splits: "R" "$" "50" -> "R$ 50", "2" ".600." -> "2.600."
    for w in asr_words:
        tok = w["w"].strip()
        if merged and (re.match(r"^[.,]\d", tok) or re.fullmatch(r"[$%]", tok) or merged[-1]["w"].endswith("$")
                       or re.fullmatch(r"(R|US)", merged[-1]["w"]) and tok.startswith("$")):
            merged[-1] = {"w": merged[-1]["w"] + ("" if re.match(r"^[.,$%]", tok) else " ") + tok,
                          "start": merged[-1]["start"], "end": w["end"]}
        else:
            merged.append({"w": tok, "start": w["start"], "end": w["end"]})
    asr_words = merged
    a_chars, a_time = [], []
    for w in asr_words:
        c = chars(w["w"])
        for k, ch in enumerate(c):
            a_chars.append(ch)
            a_time.append(w["start"] + (w["end"] - w["start"]) * (k + 0.5) / len(c))
    script = text.split()
    s_chars, s_word = [], []
    for i, tok in enumerate(script):
        for ch in chars(tok):
            s_chars.append(ch); s_word.append(i)
    if not a_chars or not s_chars:
        return None
    times = [[] for _ in script]
    sm = difflib.SequenceMatcher(None, s_chars, a_chars, autojunk=False)
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            times[s_word[blk.a + k]].append(a_time[blk.b + k])
    out = []
    for i, tok in enumerate(script):
        out.append({"w": tok, "start": min(times[i]) if times[i] else None, "end": max(times[i]) if times[i] else None})
    t0, t1 = asr_words[0]["start"], asr_words[-1]["end"]
    for i, w in enumerate(out):  # interpolate words the recogniser missed
        if w["start"] is None:
            prev = next((out[j]["end"] for j in range(i - 1, -1, -1) if out[j]["end"] is not None), t0)
            nxt = next((out[j]["start"] for j in range(i + 1, len(out)) if out[j]["start"] is not None), t1)
            w["start"], w["end"] = prev, max(prev, nxt)
    for i, w in enumerate(out):  # pad tiny spans so each word is readable, keep order
        w["end"] = max(w["end"], w["start"] + 0.12)
        if i + 1 < len(out) and out[i + 1]["start"] is not None:
            w["end"] = min(w["end"], max(out[i + 1]["start"], w["start"] + 0.05))
        w["start"], w["end"] = round(w["start"], 3), round(w["end"], 3)
    return out


_MODELS = {}


def recognise(x, language, model="small"):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return None
    if model not in _MODELS:  # load once per process
        _MODELS[model] = WhisperModel(model, device="cpu", compute_type="int8")
    m = _MODELS[model]
    segs, _ = m.transcribe(x, language=language, vad_filter=False, beam_size=5)
    return " ".join(s.text.strip() for s in segs).strip()


def verify(path, text=None, language=None, max_wer=0.25, model="small", always_asr=False):
    """always_asr: still run speech recognition when a signal check fails (a final mix with music can
    deviate from a dry voice yet be perfectly intelligible; the recogniser then has the last word)."""
    res = {"file": path, "status": "pass", "checks": {}, "reasons": []}
    x, err = decode(path)
    if x is None:
        res.update(status="fail", reasons=[f"cannot decode audio: {err}"])
        return res
    sc = signal_checks(x)
    for k, v in sc.items():
        lo, hi = LIMITS.get(k, (None, None))
        ok = (lo is None or v >= lo) and (hi is None or v <= hi)
        res["checks"][k] = {"value": v, "expected": [lo, hi], "ok": ok}
        if not ok:
            res["reasons"].append(f"{MEANING.get(k, k)} ({k}={v})")
    if sc.get("duration_s", 0) < 0.3:
        res["reasons"].append("audio is empty or truncated")
    if text:
        exp = len(text) / 15.0  # ~15 characters per second of speech
        d = sc.get("duration_s", 0)
        ok = 0.35 * exp <= d <= 3.0 * exp + 1.0
        res["checks"]["duration_vs_text"] = {"value": d, "expected": [round(0.35 * exp, 2), round(3 * exp + 1, 2)], "ok": ok}
        if not ok:
            res["reasons"].append("duration doesn't match the text length (incomplete or garbage audio)")
    if res["reasons"]:
        res["status"] = "fail"
        if not always_asr:
            return res
    if text:
        hyp = recognise(x, language, model)
        if hyp is None:
            res["status"] = "unverified"
            res["reasons"].append("speech recogniser not installed (pip install faster-whisper): intelligibility not proven")
        else:
            w = wer(text, hyp, language)
            res["checks"]["recognised_text"] = {"value": hyp}
            res["checks"]["word_error_rate"] = {"value": round(w, 3), "expected": [None, max_wer], "ok": w <= max_wer}
            if w > max_wer:
                res["status"] = "fail"
                res["reasons"].append(f"narration not intelligible or different from the script (WER {w:.0%})")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--text")
    ap.add_argument("--spec", help="compare against all scene texts (say/text) of this spec")
    ap.add_argument("--language")
    ap.add_argument("--max-wer", type=float, default=0.25)
    ap.add_argument("--model", default="small")
    a = ap.parse_args()
    text = a.text
    if a.spec:
        sp = json.load(open(a.spec, encoding="utf-8"))
        text = " ".join(sc.get("say") or sc.get("text", "") for sc in sp["scenes"])
    res = verify(a.audio, text, a.language, a.max_wer, a.model)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    sys.exit({"pass": 0, "fail": 1, "unverified": 3}[res["status"]])


if __name__ == "__main__":
    main()
