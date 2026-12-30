# -*- coding: utf-8 -*-
"""
indicf5_bridge.py — IndicF5 (ਪੰਜਾਬੀ voice-cloning TTS) ਦਾ ਪੁਲ
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਸਮੱਸਿਆ: Studio ਤੁਹਾਡੇ .venv (Python 3.9, torch ਨਹੀਂ) ਵਿੱਚ ਚੱਲਦਾ ਹੈ; IndicF5
         .venv_indicf5 (Python 3.12 + torch + f5_tts) ਵਿੱਚ ਹੈ. ਇੱਕ process ਵਿੱਚ
         ਦੋਵੇਂ ਨਹੀਂ ਚੱਲ ਸਕਦੇ.
ਹੱਲ:    ਇਹੀ ਫਾਈਲ ਦੋ ਕੰਮ ਕਰਦੀ ਹੈ —
  • ਸਰਵਰ (IndicF5 venv ਵਿੱਚ):  .venv_indicf5/bin/python indicf5_bridge.py --serve
      model ਇੱਕ ਵਾਰ ਲੋਡ, ਫਿਰ stdin ਤੋਂ JSON ਹੁਕਮ → WAV. (ਤੁਹਾਡੀ indicf5_test.py
      ਵਾਲਾ ਹੀ ਲੋਡਿੰਗ ਢੰਗ: 6Morpheus6/IndicF5 mirror, "_orig_mod." prefix ਸਾਫ਼)
  • ਕਲਾਇੰਟ (Studio ਵਿੱਚ):
        from indicf5_bridge import IndicF5Bridge
        tts = IndicF5Bridge()
        tts.synth("ਨਵੀਂ ਲਾਈਨ", "out.wav", ref_audio="ref.wav", ref_text="ref ਦੇ ਸਹੀ ਸ਼ਬਦ")
        tts.close()

ਸੁਰੱਖਿਆ: ਸ਼ੁਰੂ ਕਰਨ ਤੋਂ ਪਹਿਲਾਂ ਖ਼ਾਲੀ RAM ਚੈੱਕ (ਤੁਹਾਡੇ ਨੋਟ ਅਨੁਸਾਰ Qwythos ਨਾਲ
          Metal OOM crash-loop ਹੋ ਚੁੱਕੇ ਹਨ). ਘੱਟ RAM → ਸਾਫ਼ ਸੁਨੇਹਾ, crash ਨਹੀਂ.
          ਮੂਲ device = cpu (MPS Qwythos ਨਾਲ Metal ਸਾਂਝਾ ਕਰਦਾ ਹੈ).
ਨੈਤਿਕਤਾ: ਕਿਸੇ ਅਸਲ ਵਿਅਕਤੀ ਦੀ ਆਵਾਜ਼ ਲਈ ਉਸ ਦੀ/ਪਰਿਵਾਰ ਦੀ ਸਹਿਮਤੀ. ref ਫਾਈਲ ਨਾਲ
          consent ਦਰਜ ਕਰੋ (consent= ਵਿੱਚ) — ਇਹ ਹਰ output ਦੇ .json ਵਿੱਚ ਲਿਖਿਆ ਜਾਂਦਾ.
"""

# ── ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ ਲੱਭੋ ਤਾਂ ਜੋ ਇਹ ਫਾਈਲ ਕਿਤੋਂ ਵੀ ਸਿੱਧੀ ਚੱਲੇ (2026-10 ਢਾਂਚਾ, amrit_paths.py ਵੇਖੋ) ──
import os as _amrit_os, sys as _amrit_sys
_amrit_root = _amrit_os.path.dirname(_amrit_os.path.abspath(__file__))
while not _amrit_os.path.exists(_amrit_os.path.join(_amrit_root, "amrit_paths.py")) \
        and _amrit_root != _amrit_os.path.dirname(_amrit_root):
    _amrit_root = _amrit_os.path.dirname(_amrit_root)
if _amrit_root not in _amrit_sys.path:
    _amrit_sys.path.insert(0, _amrit_root)
import amrit_paths  # noqa: E402,F401
# ─────────────────────────────────────────────────────────────────────────────────────────
import os, sys, json, time, glob, re, subprocess, threading, platform

HERE = str(amrit_paths.ROOT)   # .venv_indicf5 ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ ਵਿੱਚ ਹੈ
DEFAULT_PY = os.path.join(HERE, ".venv_indicf5", "bin", "python")
HF_GLOB = "~/.cache/huggingface/hub/models--6Morpheus6--IndicF5/snapshots/*/"
MIN_FREE_GB = 3.0


# ═══════════════════════════════════════════════════════════════
#  ਸਾਂਝੇ ਸੰਦ
# ═══════════════════════════════════════════════════════════════
def free_ram_gb():
    """ਖ਼ਾਲੀ + ਵਾਪਸ ਲਈ ਜਾ ਸਕਣ ਵਾਲੀ RAM (GB). macOS: vm_stat; Linux: /proc/meminfo."""
    try:
        if platform.system() == "Darwin":
            out = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
            page = int(re.search(r"page size of (\d+)", out).group(1))
            def pages(k):
                m = re.search(rf"{k}:\s+(\d+)", out)
                return int(m.group(1)) if m else 0
            free = pages("Pages free") + pages("Pages inactive") + pages("Pages purgeable")
            return free * page / 1e9
        with open("/proc/meminfo") as f:
            mi = dict(l.split(":", 1) for l in f)
        return int(mi["MemAvailable"].split()[0]) / 1e6
    except Exception:
        return -1.0


def split_sentences(text, max_chars=220):
    """ਲੰਬੀ ਲਿਖਤ → ਵਾਕ (। . ? ! ॥). F5 ਛੋਟੇ ਟੁਕੜਿਆਂ ਤੇ ਵਧੀਆ ਬੋਲਦਾ ਹੈ."""
    parts = re.split(r"(?<=[।॥.?!])\s+", text.strip())
    out, cur = [], ""
    for p in parts:
        if not p:
            continue
        if len(cur) + len(p) + 1 <= max_chars:
            cur = (cur + " " + p).strip()
        else:
            if cur:
                out.append(cur)
            while len(p) > max_chars:                      # ਬਹੁਤ ਲੰਬਾ ਵਾਕ → ਕਾਮਿਆਂ ਤੇ
                cut = p.rfind(",", 0, max_chars)
                cut = cut if cut > 40 else max_chars
                out.append(p[:cut + 1].strip())
                p = p[cut + 1:].strip()
            cur = p
    if cur:
        out.append(cur)
    return out


# ═══════════════════════════════════════════════════════════════
#  ਸਰਵਰ — IndicF5 venv ਵਿੱਚ ਚੱਲਦਾ ਹੈ
# ═══════════════════════════════════════════════════════════════
class _Server:
    def __init__(self, device="cpu", mock=False):
        self.device = device
        self.mock = mock
        self.model = self.vocoder = None
        self._ref_cache = {}

    def load(self):
        if self.mock:
            return "mock"
        import torch, torchaudio, soundfile as sf

        def _sf_load(path, *a, **k):     # torchaudio 2.11 ਨੂੰ torchcodec ਚਾਹੀਦਾ; soundfile ਵਰਤੋ
            data, sr = sf.read(str(path), dtype="float32", always_2d=True)
            return torch.from_numpy(data.T.copy()), sr
        torchaudio.load = _sf_load
        from f5_tts.model import DiT
        from f5_tts.infer.utils_infer import load_model, load_vocoder
        from safetensors.torch import load_file
        snaps = sorted(glob.glob(os.path.expanduser(HF_GLOB)))
        if not snaps:
            raise RuntimeError("IndicF5 model ਨਹੀਂ ਮਿਲਿਆ: " + HF_GLOB)
        snap = snaps[-1]
        cfg = dict(dim=1024, depth=22, heads=16, ff_mult=2, text_dim=512, conv_layers=4)
        model = load_model(DiT, cfg, mel_spec_type="vocos",
                           vocab_file=os.path.join(snap, "checkpoints", "vocab.txt"),
                           device=self.device)
        sd = load_file(os.path.join(snap, "model.safetensors"), device="cpu")

        def strip(k):
            for pre in ("ema_model._orig_mod.", "ema_model.", "_orig_mod."):
                if k.startswith(pre):
                    return k[len(pre):]
            return k
        sd = {strip(k): v for k, v in sd.items() if not k.startswith(("step", "initted"))}
        res = model.load_state_dict(sd, strict=False)
        if len(res.missing_keys) > 20:
            raise RuntimeError(f"checkpoint ਮੇਲ ਨਹੀਂ ਖਾਂਦਾ: missing={len(res.missing_keys)}")
        self.model = model.to(self.device).eval()
        self.vocoder = load_vocoder(vocoder_name="vocos", device=self.device)
        return f"loaded (missing={len(res.missing_keys)}, unexpected={len(res.unexpected_keys)})"

    def synth(self, req):
        import numpy as np, soundfile as sf
        t0 = time.time()
        out = req["out"]
        sents = split_sentences(req["text"], req.get("max_chars", 220))
        gap = np.zeros(int(24000 * req.get("gap", 0.18)), dtype=np.float32)
        pieces = []
        if self.mock:
            for s in sents:                         # ਟੈਸਟ: ਹਰ ਅੱਖਰ ~60ms ਟੋਨ
                n = int(24000 * 0.06 * max(4, len(s)))
                t = np.arange(n) / 24000
                pieces += [0.2 * np.sin(2 * np.pi * 180 * t).astype(np.float32), gap]
            sr = 24000
        else:
            from f5_tts.infer.utils_infer import preprocess_ref_audio_text, infer_process
            key = (req["ref_audio"], req["ref_text"])
            if key not in self._ref_cache:
                self._ref_cache[key] = preprocess_ref_audio_text(
                    req["ref_audio"], req["ref_text"], device=self.device)
            ref_audio, ref_text = self._ref_cache[key]
            sr = 24000
            for s in sents:
                wav, sr, _ = infer_process(ref_audio, ref_text, s, self.model, self.vocoder,
                                           mel_spec_type="vocos", speed=req.get("speed", 1.0),
                                           nfe_step=req.get("nfe_step", 16),
                                           cfg_strength=req.get("cfg_strength", 2.0),
                                           device=self.device)
                pieces += [np.asarray(wav, dtype=np.float32), gap]
        y = np.concatenate(pieces[:-1]) if pieces else np.zeros(1, np.float32)
        pk = float(np.max(np.abs(y))) or 1.0
        if pk > 0.99:
            y = y / pk * 0.95
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        sf.write(out, y, sr)
        meta = {k: req.get(k) for k in ("ref_audio", "ref_text", "consent", "text")}
        meta.update({"engine": "indicf5" + ("(mock)" if self.mock else ""),
                     "sentences": len(sents), "seconds": round(len(y) / sr, 2),
                     "made": time.strftime("%Y-%m-%d %H:%M")})
        with open(os.path.splitext(out)[0] + ".json", "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        return {"ok": True, "out": out, "audio_sec": meta["seconds"],
                "took_sec": round(time.time() - t0, 1), "sentences": len(sents)}


def serve(device="cpu", mock=False):
    srv = _Server(device, mock)
    try:
        info = srv.load()
        print(json.dumps({"ready": True, "info": info}), flush=True)
    except Exception as e:
        print(json.dumps({"ready": False, "error": str(e)[:400]}), flush=True)
        return 1
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            if req.get("cmd") == "quit":
                break
            resp = srv.synth(req)
        except Exception as e:
            resp = {"ok": False, "error": f"{type(e).__name__}: {str(e)[:300]}"}
        print(json.dumps(resp, ensure_ascii=False), flush=True)
    return 0


# ═══════════════════════════════════════════════════════════════
#  ਕਲਾਇੰਟ — Studio ਵਿੱਚ ਵਰਤੋ
# ═══════════════════════════════════════════════════════════════
class IndicF5Bridge:
    def __init__(self, python=None, device="cpu", min_free_gb=MIN_FREE_GB,
                 mock=False, load_timeout=600):
        self.python = python or os.environ.get("AMRIT_INDICF5_PY", DEFAULT_PY)
        self.device = device
        self.min_free_gb = min_free_gb
        self.mock = mock
        self.load_timeout = load_timeout
        self.proc = None
        self._lock = threading.Lock()

    def status(self):
        snaps = glob.glob(os.path.expanduser(HF_GLOB))
        return {"python": self.python, "python_exists": os.path.exists(self.python),
                "model_found": bool(snaps), "free_ram_gb": round(free_ram_gb(), 1),
                "running": self.proc is not None and self.proc.poll() is None}

    def _read_json(self, timeout):
        box = {}

        def rd():
            box["line"] = self.proc.stdout.readline()
        th = threading.Thread(target=rd, daemon=True)
        th.start()
        th.join(timeout)
        if th.is_alive():
            raise TimeoutError(f"IndicF5 ਨੇ {timeout}s ਵਿੱਚ ਜਵਾਬ ਨਹੀਂ ਦਿੱਤਾ")
        line = box.get("line", "")
        if not line:
            err = self.proc.stderr.read()[-800:] if self.proc.stderr else ""
            raise RuntimeError(f"IndicF5 process ਬੰਦ ਹੋ ਗਿਆ. {err}")
        return json.loads(line)

    def start(self):
        if self.proc is not None and self.proc.poll() is None:
            return {"ready": True}
        if not os.path.exists(self.python):
            raise RuntimeError(f"IndicF5 Python ਨਹੀਂ ਮਿਲਿਆ: {self.python}")
        free = free_ram_gb()
        if 0 <= free < self.min_free_gb and not self.mock:
            raise MemoryError(
                f"ਸਿਰਫ਼ {free:.1f} GB RAM ਖ਼ਾਲੀ (ਘੱਟੋ-ਘੱਟ {self.min_free_gb} GB ਚਾਹੀਦੀ). "
                "Qwythos/ਹੋਰ ਭਾਰੀ ਪ੍ਰੋਗਰਾਮ ਬੰਦ ਕਰਕੇ ਫਿਰ ਕੋਸ਼ਿਸ਼ ਕਰੋ — ਨਹੀਂ ਤਾਂ Mac "
                "crash ਹੋ ਸਕਦਾ ਹੈ.")
        args = [self.python, os.path.abspath(__file__), "--serve", "--device", self.device]
        if self.mock:
            args.append("--mock")
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTORCH_ENABLE_MPS_FALLBACK="1")
        self.proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True, encoding="utf-8",
                                     bufsize=1, env=env, cwd=HERE)
        msg = self._read_json(self.load_timeout)
        if not msg.get("ready"):
            self.close()
            raise RuntimeError(f"IndicF5 ਲੋਡ ਨਹੀਂ ਹੋਇਆ: {msg.get('error')}")
        return msg

    def synth(self, text, out, ref_audio, ref_text, consent="", speed=1.0,
              nfe_step=16, timeout=900):
        """ਹਵਾਲਾ ਆਵਾਜ਼ (5-15s, ਸਾਫ਼) + ਉਸ ਦੇ ਸਹੀ ਸ਼ਬਦ → ਉਸੇ ਆਵਾਜ਼ ਵਿੱਚ ਨਵੀਂ ਲਿਖਤ."""
        if not ref_text.strip():
            raise ValueError("ref_text ਜ਼ਰੂਰੀ ਹੈ (ਹਵਾਲਾ recording ਦੇ ਬਿਲਕੁਲ ਸਹੀ ਸ਼ਬਦ)")
        with self._lock:
            self.start()
            req = {"text": text, "out": os.path.abspath(out),
                   "ref_audio": os.path.abspath(ref_audio), "ref_text": ref_text,
                   "consent": consent, "speed": speed, "nfe_step": nfe_step}
            self.proc.stdin.write(json.dumps(req, ensure_ascii=False) + "\n")
            self.proc.stdin.flush()
            resp = self._read_json(timeout)
        if not resp.get("ok"):
            raise RuntimeError(resp.get("error", "IndicF5 error"))
        return resp

    def close(self):
        if self.proc is not None:
            try:
                if self.proc.poll() is None:
                    self.proc.stdin.write(json.dumps({"cmd": "quit"}) + "\n")
                    self.proc.stdin.flush()
                    self.proc.wait(timeout=10)
            except Exception:
                self.proc.kill()
            self.proc = None

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--serve", action="store_true")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--mock", action="store_true", help="model ਬਿਨਾਂ protocol ਟੈਸਟ")
    a = ap.parse_args()
    if a.serve:
        sys.exit(serve(a.device, a.mock))
    # ਟੈਸਟ: mock ਸਰਵਰ ਨਾਲ ਪੂਰਾ ਪੁਲ (ਇਸੇ Python ਨਾਲ)
    import tempfile
    print("IndicF5 Bridge — ਟੈਸਟ (mock: ਅਸਲ model ਬਿਨਾਂ, ਸਿਰਫ਼ ਪੁਲ ਪਰਖਿਆ)")
    print("  ਵਾਕ-ਵੰਡ:", split_sentences("ਪਹਿਲਾ ਵਾਕ ਹੈ। ਦੂਜਾ ਵਾਕ? ਤੀਜਾ! " + "ਲੰਬਾ, " * 60)[:3])
    print(f"  ਖ਼ਾਲੀ RAM: {free_ram_gb():.1f} GB")
    d = tempfile.mkdtemp()
    ref = os.path.join(d, "ref.wav")
    import numpy as np, soundfile as sf
    sf.write(ref, np.zeros(24000, np.float32), 24000)
    b = IndicF5Bridge(python=sys.executable, mock=True)
    print("  status:", b.status())
    r = b.synth("ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ। ਇਹ ਪੁਲ ਦਾ ਟੈਸਟ ਹੈ।", os.path.join(d, "o.wav"), ref, "ਹਵਾਲਾ",
                consent="ਟੈਸਟ")
    r2 = b.synth("ਦੂਜੀ ਬੇਨਤੀ — model ਦੁਬਾਰਾ ਲੋਡ ਨਹੀਂ ਹੁੰਦਾ।", os.path.join(d, "o2.wav"), ref, "ਹਵਾਲਾ")
    print("  ਨਤੀਜਾ:", r, "\n         ", r2)
    print("  ਨਾਲ ਦਾ json:", json.load(open(os.path.join(d, "o.json"), encoding="utf-8"))["consent"])
    b.close()
    try:
        IndicF5Bridge(python="/nope/python").start()
    except RuntimeError as e:
        print("  ਗ਼ਲਤ Python → ਸਾਫ਼ ਸੁਨੇਹਾ ✅:", str(e)[:60])
    print("✅ Bridge ਤਿਆਰ — ਅਸਲ model Mac ਤੇ .venv_indicf5 ਨਾਲ")
