#!/usr/bin/env python3
"""Natural narrator voice: Resemble AI's Chatterbox-Turbo (MIT licence) run on the CPU with onnxruntime.

Added Dec 19, 2026 (the user: the Kokoro narrator still sounded robotic, and post-editing its pitch made it
worse). Chatterbox speaks with a human cadence and real intonation; it copies the timbre of a short
reference clip, so each Kokoro voice name (am_fenrir, af_bella, ...) keeps its familiar sound: the reference
clip is that Kokoro voice reading a few sentences, made once and cached. No real person's voice is cloned.

Model files (about 3.1 GB) download once per workspace from Hugging Face (ResembleAI/chatterbox-turbo-ONNX)
into $CLIPKIT_WORK/chatterbox/turbo; the environment must allow huggingface.co and us.aws.cdn.hf.co.

  python tools/chatterbox_voice.py say "In this town, nobody climbs the wall." --voice am_fenrir --out x.wav
"""
import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

WORK = Path(os.environ.get("CLIPKIT_WORK", Path.home() / "rawcut-work"))
MODEL_ID = "ResembleAI/chatterbox-turbo-ONNX"
MODEL_DIR = WORK / "chatterbox" / "turbo"
REF_DIR = WORK / "voice_ref"
SR = 24000
START, STOP, SILENCE = 6561, 6562, 4299
PARTS = ("speech_encoder", "embed_tokens", "conditional_decoder", "language_model")
# what each Kokoro voice reads for its reference clip: calm, varied storytelling, about 10 s
REF_TEXT = ("Every night, a paper plane landed on my window. Folded the exact way my brother taught me. "
            "Mom said it was just the wind. But I knew better.")


def _pip(*pkgs):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", *pkgs], check=True)


def ensure_model():
    """Download the ONNX graphs and weights once (about 40 s on the cloud network)."""
    need = ["tokenizer.json"] + [f"onnx/{p}{e}" for p in PARTS for e in (".onnx", ".onnx_data")]
    if all((MODEL_DIR / n).exists() for n in need):
        return MODEL_DIR
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")  # plain HTTPS through the CDN host the environment allows
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    try:
        from huggingface_hub import hf_hub_download
    except ImportError:
        _pip("huggingface_hub")
        from huggingface_hub import hf_hub_download
    print("downloading the Chatterbox voice model once (~3.1 GB)...", flush=True)
    for n in need:
        sub, _, name = n.rpartition("/")
        hf_hub_download(MODEL_ID, name, subfolder=sub or None, local_dir=str(MODEL_DIR))
    return MODEL_DIR


def normalize(text):
    """Chatterbox reads best with plain punctuation, a capital first letter and a closing mark."""
    t = text.replace("*", "").replace("…", "...").replace("—", ", ").replace("–", ", ")
    t = t.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    t = re.sub(r"\s+", " ", t).strip()
    if not t:
        return t
    t = t[0].upper() + t[1:]
    if t[-1] not in ".!?\"')]":
        t += "."
    return t


class ChatterboxVoice:
    def __init__(self, threads=None):
        try:
            import onnxruntime as ort
            from tokenizers import Tokenizer
        except ImportError:
            _pip("onnxruntime", "tokenizers<1")
            import onnxruntime as ort
            from tokenizers import Tokenizer
        d = ensure_model()
        so = ort.SessionOptions()
        so.intra_op_num_threads = int(threads or os.cpu_count() or 4)
        so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        mk = lambda p: ort.InferenceSession(str(d / "onnx" / f"{p}.onnx"), so, providers=["CPUExecutionProvider"])  # noqa: E731
        self.enc, self.emb, self.dec, self.lm = (mk(p) for p in PARTS)
        self.tok = Tokenizer.from_file(str(d / "tokenizer.json"))
        self.kv = [(i.name, np.float16 if i.type == "tensor(float16)" else np.float32)
                   for i in self.lm.get_inputs() if "past_key_values" in i.name]
        self._spk = {}

    # --- speaker -------------------------------------------------------------------------------------------
    def speaker(self, ref):
        """Conditioning from a reference clip: a .wav path, or a Kokoro voice name (its clip is made once)."""
        path = Path(ref) if str(ref).endswith(".wav") else kokoro_ref(ref)
        key = str(path)
        if key not in self._spk:
            import soundfile as sf
            a, sr = sf.read(str(path), dtype="float32")
            if a.ndim > 1:
                a = a.mean(1)
            if sr != SR:
                a = np.interp(np.linspace(0, len(a) - 1, int(len(a) * SR / sr)), np.arange(len(a)), a).astype(np.float32)
            self._spk[key] = self.enc.run(None, {"audio_values": a[np.newaxis, :].astype(np.float32)})
        return self._spk[key]

    # --- synthesis -----------------------------------------------------------------------------------------
    def say(self, text, voice="am_fenrir", temperature=0.8, top_p=0.95, top_k=1000, repetition=1.2, seed=0):
        """Text -> float32 audio at 24 kHz."""
        text = normalize(text)
        cond, prompt, spk_emb, spk_feat = self.speaker(voice)
        ids = np.array([self.tok.encode(text).ids], dtype=np.int64)
        rng = np.random.default_rng(seed)
        out = [START]
        max_new = min(1500, 40 * max(1, len(text.split())) + 120)
        x = self.emb.run(None, {"input_ids": ids})[0]
        x = np.concatenate((cond, x), axis=1)
        b, n, _ = x.shape
        past = {k: np.zeros([b, 16, 0, 64], dtype=t) for k, t in self.kv}
        mask = np.ones((b, n), dtype=np.int64)
        pos = np.arange(n, dtype=np.int64)[None, :]
        for _ in range(max_new):
            logits, *present = self.lm.run(None, dict(inputs_embeds=x, attention_mask=mask, position_ids=pos, **past))
            lg = logits[0, -1, :].astype(np.float64)
            seen = np.array(sorted(set(out)))
            lg[seen] = np.where(lg[seen] < 0, lg[seen] * repetition, lg[seen] / repetition)
            nxt = self._sample(lg, temperature, top_p, top_k, rng)
            out.append(nxt)
            if nxt == STOP:
                break
            x = self.emb.run(None, {"input_ids": np.array([[nxt]], dtype=np.int64)})[0]
            mask = np.concatenate([mask, np.ones((b, 1), dtype=np.int64)], axis=1)
            pos = pos[:, -1:] + 1
            for (k, _), v in zip(self.kv, present):
                past[k] = v
        toks = np.array([[t for t in out[1:] if t < START]], dtype=np.int64)
        toks = np.concatenate([prompt, toks, np.full((1, 3), SILENCE, dtype=np.int64)], axis=1)
        wav = self.dec.run(None, dict(speech_tokens=toks, speaker_embeddings=spk_emb, speaker_features=spk_feat))[0]
        return np.asarray(wav, np.float32).reshape(-1)

    @staticmethod
    def _sample(lg, temperature, top_p, top_k, rng):
        if temperature <= 0:
            return int(np.argmax(lg))
        lg = lg / temperature
        if top_k and top_k < len(lg):
            cut = np.partition(lg, -top_k)[-top_k]
            lg = np.where(lg < cut, -np.inf, lg)
        p = np.exp(lg - lg.max())
        p /= p.sum()
        order = np.argsort(-p)
        keep = order[: int(np.searchsorted(np.cumsum(p[order]), top_p)) + 1]
        q = np.zeros_like(p)
        q[keep] = p[keep]
        q /= q.sum()
        return int(rng.choice(len(q), p=q))


def kokoro_ref(voice, speed=0.95, pitch_up=1.0):
    """The reference clip for a Kokoro voice name (a blend like 'am_fenrir*0.7+am_puck*0.3' works too);
    pitch_up > 1 plays it that much faster with the pitch rising (the Dec 19 narrator: am_fenrir 0.9 x 1.05)."""
    REF_DIR.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^a-z0-9_]+", "_", voice.lower()) + f"_s{speed:g}_p{pitch_up:g}"
    path = REF_DIR / f"{safe}.wav"
    if not path.exists():
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import soundfile as sf
        import story_maker as sm
        n = sm.KokoroNarrator(voice, speed, 0.35, 0.12)
        a, _ = n.say_timed(REF_TEXT, speed=speed) if n.timed else (n.say(REF_TEXT), None)
        a = np.asarray(a, np.float32)
        if pitch_up != 1.0:
            m = int(len(a) / pitch_up)
            a = np.interp(np.linspace(0, len(a) - 1, m), np.arange(len(a)), a).astype(np.float32)
        sf.write(str(path), a, n.rate)
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("say")
    s.add_argument("text")
    s.add_argument("--voice", default="am_fenrir")
    s.add_argument("--out", required=True)
    s.add_argument("--seed", type=int, default=0)
    s.add_argument("--temperature", type=float, default=0.8)
    sub.add_parser("download")
    a = ap.parse_args()
    if a.cmd == "download":
        print(ensure_model())
        return
    import soundfile as sf
    t = time.time()
    v = ChatterboxVoice()
    t1 = time.time()
    y = v.say(a.text, a.voice, temperature=a.temperature, seed=a.seed)
    sf.write(a.out, y, SR)
    print(f"load {t1 - t:.1f}s, speak {time.time() - t1:.1f}s for {len(y) / SR:.1f}s of audio -> {a.out}")


if __name__ == "__main__":
    main()
