#!/usr/bin/env python3
"""Local stand-ins for the voice APIs, so the whole audio chain can be tested without keys or network.

They speak with espeak-ng, or with a Piper neural voice when FAKE_PIPER_MODEL points to one (real synthetic speech) and follow each API's documented
response shape:
  ElevenLabs  POST /v1/text-to-speech/{voice}/with-timestamps -> JSON {audio_base64 (mp3), alignment}
  OpenAI      POST /v1/audio/speech                             -> mp3 bytes
  Realtime    WebSocket: session.created / session.update / session.updated / response.create /
              response.output_audio.delta (base64 PCM16 24 kHz) / ..._transcript.delta / response.done

Realtime failure modes (env FAKE_RT_MODE): ok, drop, stall, empty, failed, mismatch, noise, badformat, odd.
Every payload sent is also saved to $FAKE_SAVE_DIR so a test can compare it with what tts.py kept.

Usage: python fake_providers.py --http-port 8701 --ws-port 8702
"""
import argparse, asyncio, base64, json, os, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np

VOICE = os.environ.get("FAKE_ESPEAK_VOICE", "mb-br1")
SAVE = os.environ.get("FAKE_SAVE_DIR", tempfile.gettempdir())


PIPER = os.environ.get("FAKE_PIPER_MODEL")  # optional: a Piper neural voice (.onnx), clearer than espeak


def espeak_wav(text, rate):
    tmp = tempfile.mktemp(suffix=".wav")
    if PIPER:
        subprocess.run([sys.executable, "-m", "piper", "-m", PIPER, "-f", tmp], input=text.encode(), check=True, capture_output=True)
    else:
        subprocess.run(["espeak-ng", "-v", VOICE, "-s", "155", "-w", tmp, text], check=True, capture_output=True)
    out = tempfile.mktemp(suffix=".wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-ar", str(rate), "-ac", "1", "-c:a", "pcm_s16le", out], check=True)
    os.remove(tmp)
    return out


def espeak_mp3(text):
    w = espeak_wav(text, 44100)
    out = w.replace(".wav", ".mp3")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", w, "-c:a", "libmp3lame", "-b:a", "128k", out], check=True)
    os.remove(w)
    data = open(out, "rb").read(); os.remove(out)
    return data


def pcm16(text, rate=24000):
    w = espeak_wav(text, rate)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", w, "-f", "s16le", "-ac", "1", "-ar", str(rate), "-"],
                         capture_output=True, check=True).stdout
    os.remove(w)
    return raw


def save(name, data):
    os.makedirs(SAVE, exist_ok=True)
    open(os.path.join(SAVE, name), "wb").write(data)


class HTTP(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        if self.path.startswith("/v1/text-to-speech/") and "with-timestamps" in self.path:
            if not self.headers.get("xi-api-key"):
                return self._send(401, b'{"detail":"missing key"}')
            mp3 = espeak_mp3(body["text"])
            save("B_api_raw_elevenlabs.mp3", mp3)
            dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", "-"],
                                       input=mp3, capture_output=True).stdout or 1)
            chars = list(body["text"])
            step = dur / max(1, len(chars))
            al = {"characters": chars, "character_start_times_seconds": [round(k * step, 3) for k in range(len(chars))],
                  "character_end_times_seconds": [round((k + 1) * step, 3) for k in range(len(chars))]}
            return self._send(200, json.dumps({"audio_base64": base64.b64encode(mp3).decode(), "alignment": al}).encode())
        if self.path == "/v1/audio/speech":
            if not self.headers.get("Authorization", "").startswith("Bearer "):
                return self._send(401, b'{"error":"missing key"}')
            mp3 = espeak_mp3(body["input"])
            save("B_api_raw_openai_speech.mp3", mp3)
            return self._send(200, mp3, "audio/mpeg")
        self._send(404, b"{}")

    def _send(self, code, data, ctype="application/json"):
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(data)))
        self.end_headers(); self.wfile.write(data)


async def realtime(ws):
    mode = os.environ.get("FAKE_RT_MODE", "ok")
    if os.path.exists(os.path.join(SAVE, "rt_mode")):
        mode = open(os.path.join(SAVE, "rt_mode")).read().strip()
    await ws.send(json.dumps({"type": "session.created", "session": {}}))
    async for raw in ws:
        ev = json.loads(raw)
        if ev["type"] == "session.update":
            fmt = ev["session"]["audio"]["output"]["format"]
            if mode == "badformat":
                fmt = {"type": "audio/pcm", "rate": 16000}
            await ws.send(json.dumps({"type": "session.updated", "session": {"audio": {"output": {"format": fmt}}}}))
        elif ev["type"] == "response.create":
            text = ev["response"]["input"][0]["content"][0]["text"]
            if mode == "stall":
                await asyncio.sleep(3600)
            said = "Hoje vamos falar de outra coisa completamente diferente." if mode == "mismatch" else text
            pcm = pcm16(said)
            if mode == "noise":
                rng = np.random.default_rng(0)
                pcm = (rng.normal(0, 6000, len(pcm) // 2)).astype("<i2").tobytes()
            if mode == "empty":
                pcm = b""
            if mode == "odd":
                pcm = pcm + b"\x00"
            save("B_api_raw_realtime.pcm", pcm)
            step = 4800  # 0.1 s of PCM16 at 24 kHz per delta, sent in order
            for k in range(0, len(pcm), step):
                await ws.send(json.dumps({"type": "response.output_audio.delta", "delta": base64.b64encode(pcm[k:k + step]).decode()}))
                if mode == "drop" and k > len(pcm) // 2:
                    await ws.close(code=1011)
                    return
            for wd in said.split():
                await ws.send(json.dumps({"type": "response.output_audio_transcript.delta", "delta": wd + " "}))
            status = "failed" if mode == "failed" else "completed"
            await ws.send(json.dumps({"type": "response.done", "response": {"status": status,
                                                                            "status_details": {"reason": "test"} if status != "completed" else None}}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--http-port", type=int, default=8701)
    ap.add_argument("--ws-port", type=int, default=8702)
    a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.http_port), HTTP)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    import websockets

    async def ws_main():
        async with websockets.serve(realtime, "127.0.0.1", a.ws_port, max_size=None):
            await asyncio.Future()
    print(f"fake providers on http://127.0.0.1:{a.http_port} and ws://127.0.0.1:{a.ws_port}", flush=True)
    asyncio.run(ws_main())


if __name__ == "__main__":
    main()
