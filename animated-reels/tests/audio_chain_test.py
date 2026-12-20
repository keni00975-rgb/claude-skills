#!/usr/bin/env python3
"""Isolated audio-chain tests A-F, keeping every intermediate file.

Runs the REAL tts.py / render.py code against the local fake providers (fake_providers.py must be running,
see its docstring). For each provider:
  A  generate one short sentence with tts.py
  B  compare the file tts.py kept with the exact bytes the API sent (sha256 / PCM equality) + voice check
  C  convert to WAV 48 kHz stereo                                            + voice check
  D  convert to AAC 192 kbps                                                 + voice check
  E  render a video with the narration, without and with background music    + voice check of the MP4 audio
  F  after ducking + loudness normalisation: speech recognised in the final MP4 (WER), loudness, check.py
Then the Realtime failure modes: each must end with NO audio file and a clear error.

Usage: python audio_chain_test.py OUTDIR
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile, wave

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, SCRIPTS)
import voicecheck  # noqa: E402

PHRASE = "Você está perdendo dinheiro sem perceber. Veja três hábitos simples para economizar."
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "chain_out")
SAVED = os.environ.get("FAKE_SAVE_DIR", tempfile.gettempdir())
ENV = dict(os.environ, ELEVENLABS_BASE_URL="http://127.0.0.1:8701", OPENAI_BASE_URL="http://127.0.0.1:8701",
           OPENAI_REALTIME_URL="ws://127.0.0.1:8702", ELEVENLABS_API_KEY="test-only-not-a-key",
           OPENAI_API_KEY="test-only-not-a-key", NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
RESULTS = {"phrase": PHRASE, "providers": {}, "realtime_failure_modes": {}}


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, env=ENV, **kw)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def vc(path, text=PHRASE):
    r = voicecheck.verify(path, text, "pt")
    keep = {k: v.get("value") for k, v in r["checks"].items()}
    return {"status": r["status"], "reasons": r["reasons"], "wer": keep.get("word_error_rate"),
            "recognised": keep.get("recognised_text"), "signal": {k: keep[k] for k in keep if k not in ("recognised_text",)}}


def spec_for(style, audio_dir_rel, music=None):
    sp = {"style": style, "theme": "kraft" if style == "paper" else "candy", "transitions": True,
          "scenes": [{"layout": "hook", "text": PHRASE, "data": {"kicker": "Teste", "title": "Teste de narração", "icon": "coin"}}]}
    if music:
        sp["music"] = music
    return sp


def stage_provider(name, extra=()):
    d = os.path.join(OUT, name)
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    res = {}
    # A: generate
    spec = spec_for("paper", "audio")
    sp = os.path.join(d, "A_spec.json"); json.dump(spec, open(sp, "w"), ensure_ascii=False, indent=1)
    for f in os.listdir(SAVED):
        if f.startswith("B_api_raw"):
            os.remove(os.path.join(SAVED, f))
    r = sh([sys.executable, os.path.join(SCRIPTS, "tts.py"), sp, "--provider", name, "--language", "pt", "--verify", "on", *extra])
    open(os.path.join(d, "A_tts.log"), "w").write(r.stdout + r.stderr)
    spec = json.load(open(sp))
    audio = spec["scenes"][0].get("audio")
    res["A_generate"] = {"exit": r.returncode, "file": audio, "words": len(spec["scenes"][0].get("words", []))}
    if not audio:
        res["A_generate"]["error"] = (r.stdout + r.stderr)[-600:]
        return res
    a_path = os.path.join(d, audio)
    # B: byte equality with what the API sent
    raw = [f for f in os.listdir(SAVED) if f.startswith("B_api_raw")][0]
    raw_copy = os.path.join(d, raw); shutil.copy(os.path.join(SAVED, raw), raw_copy)
    if raw.endswith(".pcm"):
        with wave.open(a_path) as w:
            kept = w.readframes(w.getnframes()); fmt = (w.getframerate(), w.getnchannels(), w.getsampwidth())
        same = kept == open(raw_copy, "rb").read()
        res["B_original"] = {"api_payload": raw, "kept_file": audio, "pcm_identical": same, "wav_format": fmt}
    else:
        res["B_original"] = {"api_payload": raw, "kept_file": audio, "sha256_api": sha(raw_copy), "sha256_kept": sha(a_path),
                             "identical": sha(raw_copy) == sha(a_path)}
    res["B_original"]["voice"] = vc(a_path)
    # C: WAV 48 kHz stereo
    c = os.path.join(d, "C_48k_stereo.wav")
    sh(["ffmpeg", "-v", "error", "-y", "-i", a_path, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", c])
    res["C_wav"] = {"file": os.path.basename(c), "voice": vc(c)}
    # D: AAC 192k
    dd = os.path.join(d, "D_aac192.m4a")
    sh(["ffmpeg", "-v", "error", "-y", "-i", c, "-c:a", "aac", "-b:a", "192k", dd])
    res["D_aac"] = {"file": os.path.basename(dd), "voice": vc(dd)}
    # E/F: render, without and with music
    for tag, music in (("E1_sem_musica", None), ("E2_com_musica", MUSIC)):
        s2 = dict(spec); s2["scenes"] = [dict(spec["scenes"][0])]
        if music:
            s2["music"] = music
        p2 = os.path.join(d, tag + ".json"); json.dump(s2, open(p2, "w"), ensure_ascii=False, indent=1)
        mp4 = os.path.join(d, tag + ".mp4")
        rr = sh([sys.executable, os.path.join(SCRIPTS, "render.py"), p2, mp4])
        open(os.path.join(d, tag + ".render.log"), "w").write(rr.stdout + rr.stderr)
        wavx = os.path.join(d, tag + "_audio_extraido.wav")
        sh(["ffmpeg", "-v", "error", "-y", "-i", mp4, "-vn", "-c:a", "pcm_s16le", wavx])
        ck = sh([sys.executable, os.path.join(SCRIPTS, "check.py"), mp4, "--spec", p2])
        cj = json.load(open(mp4 + ".check.json")) if os.path.exists(mp4 + ".check.json") else {}
        side = json.load(open(mp4 + ".render.json")) if os.path.exists(mp4 + ".render.json") else {}
        res[tag] = {"render_exit": rr.returncode, "mp4": os.path.basename(mp4), "voice_in_mp4": vc(wavx),
                    "loudness": side.get("loudness"), "check_status": cj.get("status"), "check_exit": ck.returncode}
    return res


def realtime_modes():
    out = {}
    for mode, expect in [("ok", "audio"), ("drop", "fail"), ("stall", "fail"), ("empty", "fail"), ("failed", "fail"),
                         ("badformat", "fail"), ("odd", "fail"), ("noise", "fail"), ("mismatch", "fail"),
                         ("mismatch+accept", "audio_with_real_captions")]:
        open(os.path.join(SAVED, "rt_mode"), "w").write(mode.split("+")[0])
        d = os.path.join(OUT, "realtime_modes", mode); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        sp = os.path.join(d, "spec.json"); json.dump(spec_for("paper", "audio"), open(sp, "w"), ensure_ascii=False)
        args = [sys.executable, os.path.join(SCRIPTS, "tts.py"), sp, "--provider", "openai-realtime", "--language", "pt",
                "--verify", "on", "--retries", "1"]
        if mode == "stall":
            env_t = {"OPENAI_REALTIME_TIMEOUT": "6"}
            args += []
        else:
            env_t = {}
        if "accept" in mode:
            args.append("--accept-spoken")
        r = subprocess.run(args, capture_output=True, text=True, env=dict(ENV, **env_t), timeout=400)
        log = r.stdout + r.stderr
        open(os.path.join(d, "tts.log"), "w").write(log)
        files = sorted(os.listdir(os.path.join(d, "audio")))
        sc = json.load(open(sp))["scenes"][0]
        got = "audio" if sc.get("audio") else "fail"
        if sc.get("spoken_text"):
            got = "audio_with_real_captions"
        out[mode] = {"expected": expect, "result": got, "passed": got == expect, "exit": r.returncode,
                     "files_left": files, "spoken_text": sc.get("spoken_text"),
                     "message": [l for l in log.splitlines() if "attempt" in l or "FAILED" in l or "captions" in l][-3:]}
    os.remove(os.path.join(SAVED, "rt_mode"))
    return out


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    MUSIC = os.path.join(OUT, "musica_teste.wav")
    if not os.path.exists(MUSIC):
        sh(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
            "sine=f=220:d=20,volume=0.5[a];sine=f=277:d=20[b];sine=f=330:d=20[c];[a][b][c]amix=3,aformat=channel_layouts=stereo",
            "-ar", "48000", MUSIC])
    only = os.environ.get("ONLY")
    for prov in ["elevenlabs", "openai-speech", "openai-realtime"]:
        if only and prov not in only:
            continue
        print("==", prov, flush=True)
        RESULTS["providers"][prov] = stage_provider(prov)
    if not only or "modes" in only:
        print("== realtime failure modes", flush=True)
        RESULTS["realtime_failure_modes"] = realtime_modes()
    json.dump(RESULTS, open(os.path.join(OUT, "audio_chain_results.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(RESULTS, ensure_ascii=False, indent=1)[:6000])
