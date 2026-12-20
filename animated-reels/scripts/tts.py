#!/usr/bin/env python3
"""Narration for a reel spec: one audio file per scene + word timings for captions.

Usage:
  python tts.py spec.json --provider elevenlabs --voice <voice_id> --language pt
  python tts.py spec.json --provider openai --voice coral --style "warm, upbeat, Brazilian Portuguese"
  python tts.py spec.json --provider edge --voice pt-BR-AntonioNeural      # free, no key (pip install edge-tts)
  python tts.py --list                                                    # providers, status, retirement dates

Writes audio/sNN.mp3 (or .wav) next to the spec and updates the spec in place
with "audio" (and "words" when timings are available) for each scene.

Provider architecture
---------------------
Every provider is a small class with the same interface (synth(text, out_base) -> (path, words|None)),
registered in PROVIDERS. "openai" is an ALIAS that points to the current OpenAI backend; when OpenAI's
speech endpoint retires, switch OPENAI_DEFAULT below to the tested replacement and nothing else changes.
If a provider returns no word timings, --align runs transcribe.py locally to get them.

API keys are read ONLY from environment variables (ELEVENLABS_API_KEY, OPENAI_API_KEY).
Never paste keys into chat; set them in the shell/environment instead.
"""
import argparse, base64, datetime, json, os, subprocess, sys, urllib.error, urllib.request, wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
# Endpoints can be overridden (local test servers, corporate proxies). Defaults are the official APIs.
ELEVEN_BASE = os.environ.get("ELEVENLABS_BASE_URL", "https://api.elevenlabs.io")
OPENAI_BASE = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com")
OPENAI_RT_URL = os.environ.get("OPENAI_REALTIME_URL", "wss://api.openai.com/v1/realtime")


class TTSError(Exception):
    """Generation failed: no file is kept, nothing that looks valid but is broken reaches the video."""


def post_json(url, headers, body, timeout=120):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={**headers, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:  # shows status + provider message only, never the request headers
        raise TTSError(f"{url.split('?')[0]} -> HTTP {e.code}: {e.read()[:400].decode(errors='ignore')}")
    except (urllib.error.URLError, TimeoutError) as e:
        raise TTSError(f"{url.split('?')[0]} unreachable: {getattr(e, 'reason', e)}")


def need_key(var):
    k = os.environ.get(var)
    if not k:
        sys.exit(f"Set {var} in the environment (never paste it into the chat).")
    return k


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


class Provider:
    name = "base"
    key_env = None
    timings = False          # returns word timings itself
    retires = None           # ISO date when the backend stops working, if announced
    experimental = False     # True = implemented from the docs, not yet proven end to end
    note = ""

    def __init__(self, a):
        self.a = a

    spoken = None             # what the provider says it spoke (Realtime), for the fidelity check

    def synth(self, text, out_base):
        raise NotImplementedError


class ElevenLabs(Provider):
    name, key_env, timings = "elevenlabs", "ELEVENLABS_API_KEY", True
    note = "paid plans for commercial use; free plan non-commercial with credit"

    def synth(self, text, out_base):
        key = need_key(self.key_env)
        url = f"{ELEVEN_BASE}/v1/text-to-speech/{self.a.voice}/with-timestamps?output_format=mp3_44100_128"
        body = {"text": text, "model_id": self.a.model or "eleven_multilingual_v2",
                "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.3, "speed": self.a.speed}}
        if self.a.language:
            body["language_code"] = self.a.language
        data = json.loads(post_json(url, {"xi-api-key": key}, body))
        if not data.get("audio_base64"):
            raise TTSError("ElevenLabs returned no audio")
        out = out_base + ".mp3"
        open(out, "wb").write(base64.b64decode(data["audio_base64"], validate=True))
        al = data.get("alignment") or data.get("normalized_alignment")
        words = words_from_chars(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]) if al else None
        return out, words


class OpenAISpeech(Provider):
    """/v1/audio/speech with gpt-4o-mini-tts (or tts-1). Retirement announced for 2027-01-06."""
    name, key_env, retires = "openai-speech", "OPENAI_API_KEY", "2027-01-06"
    note = "commercial use allowed; disclose that the voice is AI-generated"

    def synth(self, text, out_base):
        key = need_key(self.key_env)
        body = {"model": self.a.model or "gpt-4o-mini-tts", "voice": self.a.voice or "coral", "input": text,
                "response_format": "mp3", "speed": self.a.speed}
        if self.a.style:
            body["instructions"] = self.a.style
        out = out_base + ".mp3"
        open(out, "wb").write(post_json(f"{OPENAI_BASE}/v1/audio/speech", {"Authorization": f"Bearer {key}"}, body))
        return out, None


class OpenAIRealtime(Provider):
    """OpenAI's named replacement (gpt-realtime-2.1-mini) only runs on the Realtime API (WebSocket).
    Flow: session.created -> session.update (audio out, PCM16 24 kHz mono) -> session.updated ->
    response.create (conversation "none") -> response.output_audio.delta (base64 PCM, in order)
    -> response.done (must be status "completed").
    Safeguards: connect/receive/overall timeouts, dropped connection, failed/incomplete responses,
    empty or truncated audio, odd byte counts, and a transcript check against the script.
    EXPERIMENTAL: validated against a local simulator, not yet with a real key."""
    name, key_env, experimental = "openai-realtime", "OPENAI_API_KEY", True
    note = "commercial use allowed; disclose AI voice; experimental until validated with a real key"
    RATE = 24000

    def synth(self, text, out_base):
        key = need_key(self.key_env)
        try:
            import asyncio, websockets
        except ImportError:
            raise TTSError("pip install websockets")
        model = self.a.model or "gpt-realtime-2.1-mini"
        speed = max(0.25, min(1.5, self.a.speed))
        instr = ("Read the user's text aloud exactly as written, word for word, without adding, omitting or "
                 "commenting on anything. " + (self.a.style or ""))
        deadline = float(os.environ.get("OPENAI_REALTIME_TIMEOUT", 30 + len(text) * 0.25))

        async def run():
            url = f"{OPENAI_RT_URL}?model={model}"
            hdr = {"Authorization": f"Bearer {key}"}
            try:
                ws_ctx = websockets.connect(url, additional_headers=hdr, max_size=None, open_timeout=15)
            except TypeError:  # older websockets versions
                ws_ctx = websockets.connect(url, extra_headers=hdr, max_size=None, open_timeout=15)
            chunks, transcript, done = [], [], None
            loop = asyncio.get_running_loop()
            t_end = loop.time() + deadline
            async with ws_ctx as ws:
                while True:
                    left = t_end - loop.time()
                    if left <= 0:
                        raise TTSError(f"Realtime: no complete response within {deadline:.0f}s")
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=min(20, left))
                    except asyncio.TimeoutError:
                        raise TTSError("Realtime: server stopped sending (timeout)")
                    except websockets.ConnectionClosed as e:
                        raise TTSError(f"Realtime: connection closed before the response finished ({e.code})")
                    ev = json.loads(raw)
                    t = ev.get("type", "")
                    if t == "session.created":
                        await ws.send(json.dumps({"type": "session.update", "session": {
                            "type": "realtime", "output_modalities": ["audio"], "instructions": instr,
                            "audio": {"output": {"format": {"type": "audio/pcm", "rate": self.RATE},
                                                 "voice": self.a.voice or "marin", "speed": speed}}}}))
                    elif t == "session.updated":
                        fmt = (((ev.get("session") or {}).get("audio") or {}).get("output") or {}).get("format") or {}
                        if fmt and (fmt.get("type") not in (None, "audio/pcm") or fmt.get("rate", self.RATE) != self.RATE):
                            raise TTSError(f"Realtime: server set output format {fmt}, expected PCM16 {self.RATE} Hz")
                        await ws.send(json.dumps({"type": "response.create", "response": {
                            "conversation": "none", "output_modalities": ["audio"],
                            "input": [{"type": "message", "role": "user", "content": [{"type": "input_text", "text": text}]}]}}))
                    elif t == "response.output_audio.delta":
                        chunks.append(base64.b64decode(ev["delta"], validate=True))  # arrival order = playback order
                    elif t == "response.output_audio_transcript.delta":
                        transcript.append(ev.get("delta", ""))
                    elif t == "error":
                        raise TTSError(f"Realtime error: {(ev.get('error') or {}).get('message', ev)}")
                    elif t == "response.done":
                        done = ev.get("response") or {}
                        break
            status = done.get("status")
            if status != "completed":
                raise TTSError(f"Realtime response ended with status {status!r}: {done.get('status_details')}")
            return b"".join(chunks), "".join(transcript)

        try:
            pcm, said = asyncio.run(run())
        except (OSError, json.JSONDecodeError, ValueError) as e:
            raise TTSError(f"Realtime: {type(e).__name__}: {e}")
        if len(pcm) % 2:
            raise TTSError("Realtime: odd number of PCM bytes (corrupted stream)")
        if len(pcm) < self.RATE * 2 * 0.3:
            raise TTSError(f"Realtime: audio empty or too short ({len(pcm) / (self.RATE * 2):.2f}s)")
        out = out_base + ".wav"
        with wave.open(out, "wb") as w:  # PCM16 little-endian, mono, 24 kHz, exactly as requested
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(self.RATE); w.writeframes(pcm)
        self.spoken = said
        return out, None


class Edge(Provider):
    name, timings = "edge", True
    note = "free; commercial rights not confirmed by Microsoft - use Azure AI Speech for commercial work"

    def synth(self, text, out_base):
        try:
            import asyncio, edge_tts
        except ImportError:
            sys.exit("pip install edge-tts")
        rate = f"{int(round((self.a.speed - 1) * 100)):+d}%"
        voice = self.a.voice or "pt-BR-AntonioNeural"
        out = out_base + ".mp3"

        async def run():
            try:
                com = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
            except TypeError:  # older versions emit word boundaries by default
                com = edge_tts.Communicate(text, voice, rate=rate)
            words = []
            with open(out, "wb") as f:
                async for ch in com.stream():
                    if ch["type"] == "audio":
                        f.write(ch["data"])
                    elif ch["type"] == "WordBoundary":
                        s = ch["offset"] / 1e7
                        words.append({"w": ch["text"], "start": round(s, 3), "end": round(s + ch["duration"] / 1e7, 3)})
            return words or None
        return out, asyncio.run(run())


PROVIDERS = {p.name: p for p in (ElevenLabs, OpenAISpeech, OpenAIRealtime, Edge)}
# Aliases: what users type -> backend. Migrating OpenAI = change this one line after testing the replacement.
OPENAI_DEFAULT = "openai-speech"
ALIASES = {"openai": OPENAI_DEFAULT}


def resolve(name):
    return PROVIDERS[ALIASES.get(name, name)]


def check_retirement(cls):
    if cls.retires:
        days = (datetime.date.fromisoformat(cls.retires) - datetime.date.today()).days
        if days < 0:
            sys.exit(f"{cls.name} was retired on {cls.retires}. Use --provider openai-realtime (test it first) or another provider.")
        if days < 60:
            print(f"  NOTE: {cls.name} retires on {cls.retires} ({days} days). Plan the switch to openai-realtime.")
    if cls.experimental:
        print(f"  NOTE: {cls.name} is experimental (not yet proven end to end); listen to the result before using it.")


def align(audio_path, language, script=None):
    """Word timings via local transcription when the provider gives none. With the script, captions keep
    the script's words and only take the timings from the audio (a recogniser may misspell or print digits)."""
    tmp = audio_path + ".words.json"
    cmd = [sys.executable, os.path.join(HERE, "transcribe.py"), audio_path, tmp]
    if language:
        cmd += ["--language", language]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode or not os.path.exists(tmp):
        print("  (alignment skipped: " + (r.stderr.strip().splitlines() or ["transcribe.py failed"])[-1] + ")")
        return None
    words = json.load(open(tmp, encoding="utf-8"))
    os.remove(tmp)
    if words and script:
        import voicecheck
        words = voicecheck.snap_words(script, words, language) or words
    return words or None


def validate(path, text, a, model_transcript=None):
    """Signal checks always; speech recognition when available (or required by --verify on).
    Returns (ok, report, words_from_audio)."""
    import voicecheck
    use_asr = a.verify == "on" or (a.verify == "auto" and voicecheck.recognise is not None and _has_asr())
    rep = voicecheck.verify(path, text if use_asr else None, a.language, a.max_wer)
    if not use_asr:  # duration-vs-text is still useful without recognition
        x, _ = voicecheck.decode(path)
        d = len(x) / voicecheck.SR if x is not None else 0
        exp = len(text) / 15.0
        if not (0.35 * exp <= d <= 3.0 * exp + 1.0):
            rep["status"] = "fail"; rep["reasons"].append("duration doesn't match the text length")
    if model_transcript is not None:
        w = voicecheck.wer(text, model_transcript)
        rep["checks"]["model_transcript_wer"] = {"value": round(w, 3), "expected": [None, a.max_wer], "ok": w <= a.max_wer}
        if w > a.max_wer:
            rep["status"] = "fail"; rep["reasons"].append(f"model says it spoke different words (WER {w:.0%}): {model_transcript!r}")
    if a.verify == "on" and rep["status"] == "unverified":
        rep["status"] = "fail"
    return rep["status"] in ("pass", "unverified"), rep


def _has_asr():
    try:
        import faster_whisper  # noqa: F401
        return True
    except ImportError:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", nargs="?")
    ap.add_argument("--provider", choices=sorted(set(PROVIDERS) | set(ALIASES)))
    ap.add_argument("--voice", help="ElevenLabs voice_id, OpenAI voice name, or Edge voice short name")
    ap.add_argument("--model")
    ap.add_argument("--style", help="OpenAI only: delivery instructions (tone, pace, accent)")
    ap.add_argument("--language", help="ISO code such as pt (ElevenLabs, --align and verification)")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--align", action="store_true", help="get word timings by local transcription when the provider has none")
    ap.add_argument("--verify", choices=["auto", "on", "off"], default="auto",
                    help="check each clip is intelligible speech matching the script (auto = when faster-whisper is installed)")
    ap.add_argument("--max-wer", type=float, default=0.25)
    ap.add_argument("--retries", type=int, default=2, help="regenerations when a clip fails validation")
    ap.add_argument("--accept-spoken", action="store_true",
                    help="realtime: if the model keeps saying other words, keep the audio but take captions from what was really said")
    ap.add_argument("--only", type=int, nargs="*", help="regenerate only these scene numbers (1-based)")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        for alias, target in ALIASES.items():
            print(f"{alias:16} -> {target}")
        for p in PROVIDERS.values():
            print(f"{p.name:16} timings={'yes' if p.timings else 'no '} {'EXPERIMENTAL' if p.experimental else 'stable      '} "
                  f"retires={p.retires or '-':10} {p.note}")
        return
    if not a.spec or not a.provider:
        ap.error("spec and --provider are required")
    cls = resolve(a.provider)
    check_retirement(cls)
    prov = cls(a)
    spec = json.load(open(a.spec, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(a.spec))
    os.makedirs(os.path.join(base, "audio"), exist_ok=True)
    chars, failed = 0, []
    rpath = os.path.join(base, "audio", "tts_report.json")
    reports = json.load(open(rpath, encoding="utf-8")) if a.only and os.path.exists(rpath) else {}
    for i, sc in enumerate(spec["scenes"], 1):
        text = sc.get("say") or sc.get("text", "")
        if not text.strip() or (a.only and i not in a.only):
            continue
        final, words, rep, last_err = None, None, None, None
        for attempt in range(a.retries + 1):
            prov.spoken = None
            try:
                tmp, words = prov.synth(text, os.path.join(base, f"audio/s{i:02d}.part"))
            except Exception as e:  # any provider failure: nothing is kept, try again
                last_err = f"{type(e).__name__}: {e}"; print(f"scene {i}: attempt {attempt + 1} failed: {last_err}")
                for ext in (".mp3", ".wav"):
                    pth = os.path.join(base, f"audio/s{i:02d}.part{ext}")
                    if os.path.exists(pth):
                        os.remove(pth)
                continue
            ok, rep = validate(tmp, text, a, prov.spoken)
            if not ok and prov.spoken is not None and a.accept_spoken and attempt == a.retries:
                # keep the audio, but captions must follow what was REALLY said, from the audio itself
                aw = align(tmp, a.language)
                if aw:
                    print(f"scene {i}: model kept changing the words; captions taken from the audio itself")
                    words, ok = aw, True
                    sc["spoken_text"] = " ".join(w["w"] for w in aw)
            if ok:
                final = tmp.replace(".part", "")
                os.replace(tmp, final)
                rep["file"] = os.path.relpath(final, base)
                rep["attempts"] = attempt + 1
                break
            last_err = "; ".join(rep["reasons"])
            print(f"scene {i}: attempt {attempt + 1} rejected: {last_err}")
            os.remove(tmp)
        reports[f"scene_{i}"] = rep if final else {"status": "fail", "attempts": a.retries + 1,
                                                   "reasons": (rep or {}).get("reasons") or [last_err], "file": None}
        if not final:
            failed.append(i)
            continue
        if not words and a.align:
            words = align(final, a.language, sc.get("spoken_text") or text)
        sc["audio"] = os.path.relpath(final, base)
        sc.pop("duration", None)
        if words:
            sc["words"] = words
        else:
            sc.pop("words", None)
        chars += len(text)
        print(f"scene {i}: {sc['audio']} ok ({len(text)} chars{', word timings' if words else ''}, {rep['status']})")
    spec.setdefault("voice", {}).update({"provider": cls.name, "voice": a.voice})
    if a.language:
        spec["voice"]["language"] = a.language
    json.dump(spec, open(a.spec, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(reports, open(rpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"total characters sent: {chars}; report: audio/tts_report.json")
    if failed:
        sys.exit(f"FAILED scenes {failed}: no valid narration was produced for them (nothing broken was saved). "
                 "Fix the cause above, then rerun with --only " + " ".join(map(str, failed)))


if __name__ == "__main__":
    main()
