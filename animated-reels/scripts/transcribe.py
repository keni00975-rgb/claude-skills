#!/usr/bin/env python3
"""Word-level transcript of a voice recording or a talking-head video (for captions).

Usage:
  python transcribe.py input.mp4 words.json                 # local, free: pip install faster-whisper
  python transcribe.py input.mp4 words.json --api openai    # OpenAI Whisper API (needs OPENAI_API_KEY)
  python transcribe.py input.mp4 words.json --language pt

Output: [{"w": "Olá", "start": 0.12, "end": 0.40}, ...]  -> put it in the spec as "words".
OpenAI note: whisper-1 (the model that returns word timestamps) is listed for retirement on
2027-02-26. After that, use the local mode (default) for word timings, or pass --openai-model
with a successor that supports timestamp_granularities=word.
Always read the transcript back and fix misheard words (names, brands, numbers) before rendering.
"""
import argparse, json, os, subprocess, sys, tempfile, uuid, urllib.request, urllib.error


def to_wav(src):
    out = os.path.join(tempfile.gettempdir(), f"rs_{uuid.uuid4().hex}.mp3")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", out], check=True)
    return out


def local(path, lang, model):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("pip install faster-whisper   (or use --api openai)")
    import numpy as np
    # decode with ffmpeg ourselves (16 kHz mono float32): avoids PyAV version problems
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    audio = np.frombuffer(pcm, dtype=np.float32)
    m = WhisperModel(model, device="cpu", compute_type="int8")
    segs, _ = m.transcribe(audio, language=lang, word_timestamps=True, vad_filter=True)
    return [{"w": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)} for s in segs for w in s.words if w.word.strip()]


def openai_api(path, lang, model="whisper-1"):
    key = os.environ.get("OPENAI_API_KEY") or sys.exit("Set OPENAI_API_KEY in the environment.")
    b = uuid.uuid4().hex
    fields = [("model", model), ("response_format", "verbose_json"), ("timestamp_granularities[]", "word")]
    if lang:
        fields.append(("language", lang))
    body = b""
    for k, v in fields:
        body += f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
    body += f"--{b}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"audio.mp3\"\r\nContent-Type: audio/mpeg\r\n\r\n".encode()
    body += open(path, "rb").read() + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request("https://api.openai.com/v1/audio/transcriptions", data=body,
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": f"multipart/form-data; boundary={b}"})
    try:
        data = json.loads(urllib.request.urlopen(req, timeout=300).read())
    except urllib.error.HTTPError as e:
        sys.exit(f"OpenAI HTTP {e.code}: {e.read()[:300].decode(errors='ignore')}")
    if not data.get("words"):
        sys.exit(f"{model} returned no word timestamps; use the local mode (pip install faster-whisper).")
    return [{"w": w["word"].strip(), "start": round(w["start"], 3), "end": round(w["end"], 3)} for w in data.get("words", [])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input"); ap.add_argument("out")
    ap.add_argument("--api", choices=["local", "openai"], default="local")
    ap.add_argument("--language", default=None)
    ap.add_argument("--model", default="small", help="faster-whisper model size (tiny/base/small/medium)")
    ap.add_argument("--openai-model", default="whisper-1", help="OpenAI transcription model (needs word timestamps)")
    a = ap.parse_args()
    wav = to_wav(a.input)
    try:
        words = openai_api(wav, a.language, a.openai_model) if a.api == "openai" else local(wav, a.language, a.model)
    finally:
        os.remove(wav)
    json.dump(words, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"{len(words)} words -> {a.out}")
    print(" ".join(w["w"] for w in words)[:600])


if __name__ == "__main__":
    main()
