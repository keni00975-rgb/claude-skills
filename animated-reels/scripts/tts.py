#!/usr/bin/env python3
"""Narration for a reel spec: one audio file per scene + word timings for captions.

Usage:
  python tts.py spec.json --provider elevenlabs --voice <voice_id>
  python tts.py spec.json --provider openai --voice coral --style "warm, energetic, Brazilian Portuguese"
  python tts.py spec.json --provider edge --voice pt-BR-AntonioNeural      # free, no key (pip install edge-tts)

Writes audio/sNN.mp3 next to the spec and updates the spec in place with
"audio" (and "words" when the provider returns timings) for each scene.

API keys are read ONLY from environment variables (ELEVENLABS_API_KEY, OPENAI_API_KEY).
Never paste keys into chat; set them in the shell/environment instead.
"""
import argparse, base64, json, os, sys, urllib.request, urllib.error


def post_json(url, headers, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={**headers, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        sys.exit(f"{url} -> HTTP {e.code}: {e.read()[:400].decode(errors='ignore')}")


def words_from_chars(chars, starts, ends):
    words, cur, s0, e0 = [], "", None, None
    for c, s, e in zip(chars, starts, ends):
        if c.isspace():
            if cur:
                words.append({"w": cur, "start": round(s0, 3), "end": round(e0, 3)})
            cur, s0 = "", None
            continue
        if s0 is None:
            s0 = s
        cur += c; e0 = e
    if cur:
        words.append({"w": cur, "start": round(s0, 3), "end": round(e0, 3)})
    return words


def elevenlabs(text, voice, out, a):
    key = os.environ.get("ELEVENLABS_API_KEY") or sys.exit("Set ELEVENLABS_API_KEY in the environment.")
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128"
    body = {"text": text, "model_id": a.model or "eleven_multilingual_v2",
            "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.3, "speed": a.speed}}
    if a.language:
        body["language_code"] = a.language
    data = json.loads(post_json(url, {"xi-api-key": key}, body))
    open(out, "wb").write(base64.b64decode(data["audio_base64"]))
    al = data.get("alignment") or data.get("normalized_alignment")
    if al:
        return words_from_chars(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"])
    return None


def openai_tts(text, voice, out, a):
    key = os.environ.get("OPENAI_API_KEY") or sys.exit("Set OPENAI_API_KEY in the environment.")
    body = {"model": a.model or "gpt-4o-mini-tts", "voice": voice or "coral", "input": text, "response_format": "mp3", "speed": a.speed}
    if a.style:
        body["instructions"] = a.style
    open(out, "wb").write(post_json("https://api.openai.com/v1/audio/speech", {"Authorization": f"Bearer {key}"}, body))
    return None  # no timings: run transcribe.py, or the renderer estimates them from the audio length


def edge(text, voice, out, a):
    try:
        import asyncio, edge_tts
    except ImportError:
        sys.exit("pip install edge-tts")
    rate = f"{int(round((a.speed - 1) * 100)):+d}%"

    async def run():
        try:
            com = edge_tts.Communicate(text, voice or "pt-BR-AntonioNeural", rate=rate, boundary="WordBoundary")
        except TypeError:  # older versions emit word boundaries by default
            com = edge_tts.Communicate(text, voice or "pt-BR-AntonioNeural", rate=rate)
        words = []
        with open(out, "wb") as f:
            async for ch in com.stream():
                if ch["type"] == "audio":
                    f.write(ch["data"])
                elif ch["type"] == "WordBoundary":
                    s = ch["offset"] / 1e7
                    words.append({"w": ch["text"], "start": round(s, 3), "end": round(s + ch["duration"] / 1e7, 3)})
        return words or None
    return asyncio.run(run())


PROVIDERS = {"elevenlabs": elevenlabs, "openai": openai_tts, "edge": edge}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--provider", choices=PROVIDERS, required=True)
    ap.add_argument("--voice", help="ElevenLabs voice_id, OpenAI voice name, or Edge voice short name")
    ap.add_argument("--model")
    ap.add_argument("--style", help="OpenAI only: delivery instructions (tone, pace, accent)")
    ap.add_argument("--language", help="ElevenLabs only: ISO code such as pt")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--only", type=int, nargs="*", help="regenerate only these scene numbers (1-based)")
    a = ap.parse_args()
    spec = json.load(open(a.spec, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(a.spec))
    os.makedirs(os.path.join(base, "audio"), exist_ok=True)
    chars = 0
    for i, sc in enumerate(spec["scenes"], 1):
        text = sc.get("say") or sc.get("text", "")
        if not text.strip() or (a.only and i not in a.only):
            continue
        rel = f"audio/s{i:02d}.mp3"
        words = PROVIDERS[a.provider](text, a.voice, os.path.join(base, rel), a)
        sc["audio"] = rel
        sc.pop("duration", None)
        if words:
            sc["words"] = words
        else:
            sc.pop("words", None)
        chars += len(text)
        print(f"scene {i}: {rel} ({len(text)} chars{', word timings' if words else ''})")
    spec.setdefault("voice", {}).update({"provider": a.provider, "voice": a.voice})
    json.dump(spec, open(a.spec, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"total characters sent: {chars}")


if __name__ == "__main__":
    main()
