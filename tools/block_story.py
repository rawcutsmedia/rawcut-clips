#!/usr/bin/env python3
"""Blocky 3D storyline videos ("In this town..." stories) rendered entirely in the cloud.

A story is a JSON file (see tools/BLOCK_STORY_PROMPT.txt for the writing rules and the schema):
narration split into beats, each beat naming a set, who is where, what they do, the camera shot
and optional effects. This tool voices it (Kokoro), times every word, picks camera moves, scores
it with generated music and sound effects, draws one-word pop captions, renders the 3D scenes
(tools/blockworld.py, block_cast.py, block_sets.py) and writes queue/<stamp>-<slug>.mp4 plus a
.json sidecar.

    python tools/block_story.py check stories3d/2026-12-07/01.json
    python tools/block_story.py stills stories3d/2026-12-07/01.json      # a few frames to look at
    python tools/block_story.py make stories3d/2026-12-07/01.json --out queue
"""
import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
import wave
from datetime import datetime
from pathlib import Path

import numpy as np

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import blockworld as bw  # noqa: E402
from block_cast import EXPRESSIONS, character, face_layer, normalize_style, random_style  # noqa: E402
from block_sets import PREFABS, SET_NAMES, Builder, build_set  # noqa: E402
import block_physics as phys  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = ROOT / "fonts"
CAPTION_FONT = "Fredoka Bold"
OUT_W, OUT_H = 1080, 1920
FPS = 30
SR = 24000

ACTS = ("idle", "walk", "run", "sneak", "talk", "point", "wave", "cheer", "dance", "scared", "shocked", "sad", "cry",
        "angry", "stomp", "think", "shrug", "look_around", "sit", "lie", "sleep", "dead", "fall", "jump", "float", "fly",
        "push", "grab", "hold", "spin", "kneel", "facepalm", "laugh", "type", "eat", "salute", "tpose")
SHOTS = ("wide", "full", "medium", "close", "extreme", "two", "over", "low", "high", "pov", "back", "track", "orbit",
         "up", "top", "at", "crowd")
FX = ("shake", "flash", "fade_in", "fade_out", "red", "dark", "zoom", "rain", "snow", "confetti", "sparkle", "money",
      "hearts", "smoke", "dust", "glow", "stuff")
SFX = ("huss", "whoosh", "ding", "thud", "crunch", "boom", "door", "alarm", "magic", "pop", "cash", "heartbeat", "footsteps",
       "glitch", "splash", "riser", "bell", "knock", "zap", "slam", "cheer_crowd", "gasp_hit", "tick")
MOODS = ("mystery", "playful", "epic", "sad", "horror", "wholesome", "hype")


_FORMAT = {"name": None}  # the story being made; its format's profile (config block_story.profiles) overrides the base


def load_cfg():
    try:
        cfg = json.loads((ROOT / "config.json").read_text()).get("block_story", {})
    except Exception:
        return {}
    prof = cfg.get("profiles", {}).get(_FORMAT["name"] or "", {})
    return {**cfg, **{k: v for k, v in prof.items() if not k.startswith("_")}} if prof else cfg


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48] or "story"


def seed_of(s):
    return int(hashlib.md5(s.encode()).hexdigest()[:8], 16)


# ----------------------------------------------------------------------------- story parsing

TOKEN_RE = re.compile(r"\s+")


def parse_member(entry):
    """'dad@left walk>door scared look:me hold:phone size:1.6 y:2 yaw:3.1' or a dict -> dict."""
    if isinstance(entry, dict):
        return dict(entry)
    toks = TOKEN_RE.split(entry.strip())
    head = toks[0]
    who, _, at = head.partition("@")
    d = {"who": who}
    if at:
        d["at"] = at
    for t in toks[1:]:
        if ">" in t:
            a, _, to = t.partition(">")
            d["act"] = a or "walk"
            d["to"] = to
        elif t in EXPRESSIONS:
            d["face"] = t
        elif t in ACTS:
            d["act"] = t
        elif ":" in t:
            k, _, v = t.partition(":")
            d[k] = v
        elif t.startswith("x") and t[1:].replace(".", "").isdigit():
            d["size"] = t[1:]
        else:
            d.setdefault("unknown", []).append(t)
    return d


def spot_y(spot, b):
    if isinstance(spot, str) and spot in b.spots and len(b.spots[spot]) > 3:
        return float(b.spots[spot][3])
    return 0.0


def resolve_xz(spot, b, default):
    if spot is None:
        return default
    if isinstance(spot, (list, tuple)):
        return float(spot[0]), float(spot[1]), float(spot[2]) if len(spot) > 2 else 0.0
    s = str(spot)
    if "," in s:
        parts = [float(v) for v in s.split(",")]
        return parts[0], parts[1], parts[2] if len(parts) > 2 else 0.0
    if s in b.spots:
        x, z, yaw = b.spots[s][:3]
        return float(x), float(z), float(yaw)
    return tuple(default[:3])


def clean_words(text):
    return [w for w in text.split() if w.strip()]


ABBREV = [(r"\bMr\.", "Mister"), (r"\bMrs\.", "Missus"), (r"\bMs\.", "Miz"), (r"\bDr\.", "Doctor"),
          (r"\bSt\.(?=\s+[A-Z])", "Saint"), (r"\bJr\.", "Junior"), (r"\bvs\.?", "versus"), (r"\betc\.", "etcetera"),
          (r"\s&\s", " and "), (r"(\d+)%", r"\1 percent"), (r"\.\.\.|…", ","), (r"\s+[-–—]+\s+", ", ")]


def voice_ready(text):
    """Fix what trips the voice up: 'Mr.' read as a full stop, ellipses, dashes, symbols."""
    for pat, rep in ABBREV:
        text = re.sub(pat, rep, text)
    return text


def spoken_text(text):
    t = text.replace("*", "")
    t = re.sub(r"\s+", " ", t).strip()
    return t


# ----------------------------------------------------------------------------- voice

def get_voice_engine():
    import story_maker as sm
    cfg = load_cfg()
    v = cfg.get("narrator", "am_adam")
    narr = sm.KokoroNarrator(v, float(cfg.get("speed", 1.2)), float(cfg.get("sentence_pause", 0.24)),
                             float(cfg.get("clause_pause", 0.025)))
    return narr, sm


def voice_beats(story, narr, sm):
    """Synthesize each beat; returns list of dicts with audio (float32 @ SR) and word timings.
    voice_mode "runs" (config) reads each stretch of consecutive narrator beats in one pass, so the pitch
    and rhythm flow from line to line like a person telling it, then cuts it into beats in the pauses;
    "beat" voices every beat on its own. melody_soften then evens out the same-every-time sentence melody."""
    cfg = load_cfg()
    default_voice = cfg.get("narrator", "am_adam") if cfg.get("narrator_fixed", True) else (
        story.get("narrator") or cfg.get("narrator", "am_adam"))
    default_speed = float(cfg.get("speed", 1.2))
    styles = {}
    pitch_up = float(cfg.get("pitch_up", 1.0))
    beats = story["beats"]
    out = [None] * len(beats)
    plan = []  # per beat: None (chant) or dict(voice, speed, toks, tts, who)
    nchant = 0
    for i, beat in enumerate(beats):
        text = beat.get("say") or beat.get("line") or ""
        if cfg.get("huss_bpm") and HUSS_RE.match(text or "x"):
            if default_voice not in styles:
                styles[default_voice] = narr._voice(default_voice)
            narr.style = styles[default_voice]
            out[i] = huss_chant(narr, text, cfg, nchant, default_voice)
            nchant += 1
            plan.append(None)
            continue
        who = beat.get("who")
        member = story.get("cast", {}).get(who, {}) if who else {}
        voice = member.get("voice") if who and who != "narrator" and (beat.get("line") or beat.get("who")) else None
        voice = voice or default_voice
        speed = float(member.get("speed", default_speed)) if voice != default_voice else default_speed
        # punchlines land slower: short beats and beats that stop the music
        if beat.get("music") == "stop" or len(text.split()) <= 5:
            speed *= float(cfg.get("punch_speed", 0.88))
        disp = sm.speech_text(voice_ready(text))
        plan.append({"voice": voice, "speed": speed, "toks": clean_words(disp), "tts": spoken_text(disp), "who": who})
    # stretches of narrator beats read together (characters' lines and chants break a stretch)
    groups, cur = [], []
    for i, pl in enumerate(plan):
        ok = pl and pl["toks"] and pl["voice"] == default_voice and cfg.get("voice_mode", "beat") == "runs"
        if ok and (not cur or len(" ".join(plan[j]["tts"] for j in cur).split()) < int(cfg.get("run_words", 80))):
            cur.append(i)
            continue
        if cur:
            groups.append(cur)
        cur = [i] if ok else []
        if not ok and pl:
            groups.append([i])
    if cur:
        groups.append(cur)
    cb = chatterbox_engine(cfg)
    if cb:
        base_seed = seed_of(story.get("title", "story"))
        for i, pl in enumerate(plan):
            if pl is None:
                continue
            if not pl["toks"]:
                out[i] = {"audio": np.zeros(int(SR * 0.6), np.float32), "words": [], "voice": pl["voice"]}
                continue
            ref = cfg.get("narrator_ref") if pl["voice"] == default_voice else None
            audio, times = cb_take(cb, pl["tts"], ref or pl["voice"], base_seed + 7 * i, cfg)
            out[i] = finish_beat(audio, times, pl, SR, 1.0, default_voice, cfg)
            out[i]["engine"] = "chatterbox"
        groups = []
    for g in groups:
        pls = [plan[i] for i in g]
        voice = pls[0]["voice"]
        if voice not in styles:
            styles[voice] = narr._voice(voice)
        narr.style = styles[voice]
        if not pls[0]["toks"]:
            out[g[0]] = {"audio": np.zeros(int(SR * 0.6), np.float32), "words": [], "voice": voice}
            continue
        speed = pls[0]["speed"] if len(g) == 1 else default_speed
        full = " ".join(pl["tts"] for pl in pls)
        audio, times = take(narr, sm, full, speed, styles, voice, cfg)
        counts = [len(pl["tts"].split()) for pl in pls]
        if len(g) > 1 and len(times) != sum(counts):
            print("  (one-pass word times didn't line up; voicing those beats one by one)", flush=True)
            parts = [take(narr, sm, pl["tts"], pl["speed"], styles, voice, cfg) for pl in pls]
        else:
            audio = soften_melody(audio, narr.rate, full.split(), times, cfg)
            if len(g) == 1:
                parts = [(audio, times)]
            else:
                first = np.cumsum([0] + counts[:-1])
                last = first + np.array(counts) - 1
                cuts = [0.0] + [(times[last[k - 1]][1] + times[first[k]][0]) / 2 for k in range(1, len(g))] + [
                    len(audio) / narr.rate]
                parts = []
                for k in range(len(g)):
                    a0, a1 = cuts[k], cuts[k + 1]
                    seg = audio[int(a0 * narr.rate):int(a1 * narr.rate)]
                    parts.append((seg, [(s_ - a0, e_ - a0) for s_, e_ in times[first[k]:last[k] + 1]]))
        for i, pl, (audio, times) in zip(g, pls, parts):
            out[i] = finish_beat(audio, times, pl, narr.rate, pitch_up, default_voice, cfg)
    # the sampled huss sits at the narrator's level (huss_gain x the median loudness of the spoken lines)
    def act_rms(a):
        act = a[np.abs(a) > 0.02 * (np.abs(a).max() or 1)]
        return float(np.sqrt(np.mean(act ** 2))) if len(act) else 0.0
    spoken = [act_rms(o["audio"]) for o in out if not o.get("chant") and len(o["audio"])]
    if spoken:
        ref = float(np.median(spoken)) * float(cfg.get("huss_gain", 0.9))
        for o in out:
            if o.get("sampled") and act_rms(o["audio"]) > 0:
                o["audio"] = (o["audio"] * ref / act_rms(o["audio"])).astype(np.float32)
    return out


_CB = {"tried": False, "voice": None}


def chatterbox_engine(cfg):
    """The Chatterbox voice when config engine is "chatterbox" (short and part since Dec 19, 2026), else None.
    If it can't load (no model download), say so and fall back to Kokoro so a render never fails over it."""
    if cfg.get("engine", "kokoro") != "chatterbox":
        return None
    if not _CB["tried"]:
        _CB["tried"] = True
        try:
            import chatterbox_voice
            _CB["voice"] = chatterbox_voice.ChatterboxVoice()
        except Exception as e:
            print(f"  CHATTERBOX UNAVAILABLE, using Kokoro instead: {str(e)[:200]}", flush=True)
    return _CB["voice"]


def cb_ref(ref):
    """A reference clip for Chatterbox: a .wav path, a Kokoro voice name, or {"voice", "speed", "pitch_up"}
    (the Kokoro voice as the user approved it: am_fenrir at 0.9 played 1.05x)."""
    import chatterbox_voice
    if isinstance(ref, dict):
        return str(chatterbox_voice.kokoro_ref(ref["voice"], float(ref.get("speed", 0.95)), float(ref.get("pitch_up", 1.0))))
    return ref


def cb_take(cb, tts, ref, seed, cfg):
    """One line in the Chatterbox voice -> (audio @ SR, [(start, end)] per word). The speech recogniser both
    times the words and checks the take; a take it can't follow, or one with extra words (a stutter), is
    recorded again with another seed (up to 3 takes), keeping the clearest."""
    ref = cb_ref(ref)
    best = None
    for k in range(int(cfg.get("cb_takes", 3))):
        audio = cb.say(tts, ref, temperature=float(cfg.get("cb_temperature", 0.8)), seed=seed + 101 * k)
        score, times = heard_times(audio, tts)
        if best is None or (score is not None and score > best[0]):
            best = (score if score is not None else 1.0, audio, times)
        if score is None or score >= 0.95:
            break
    if k:
        print(f"  retake: {tts[:50]!r} -> {best[0]:.2f} after {k + 1} takes", flush=True)
    return best[1], best[2]


def heard_times(audio, text):
    """(score like heard_ratio, word times for text's words from the recogniser, gaps interpolated)."""
    import difflib
    toks = text.split()
    dur = len(audio) / SR
    rec = asr_rec()
    if rec is None:
        return None, even_times(toks, audio)
    a16 = np.interp(np.linspace(0, len(audio) - 1, int(len(audio) * 16000 / SR)), np.arange(len(audio)),
                    audio).astype(np.float32)
    st = rec.create_stream()
    st.accept_waveform(16000, a16)
    rec.decode_stream(st)
    r = st.result
    words, cur, t0 = [], "", None
    for tk, t in zip(r.tokens, r.timestamps):
        if tk.startswith(("\u2581", " ")) or cur == "":
            if cur:
                words.append([cur, t0])
            cur, t0 = tk.lstrip("\u2581 "), float(t)
        else:
            cur += tk
    if cur:
        words.append([cur, t0])
    norm = lambda t: re.sub(r"[^a-z0-9']", "", t.lower().replace("-", ""))  # noqa: E731
    sm_ = difflib.SequenceMatcher(None, [norm(t) for t in toks], [norm(w) for w, _ in words])
    extra = sum(j2 - j1 for op, i1, i2, j1, j2 in sm_.get_opcodes() if op == "insert")
    score = max(0.0, sm_.ratio() - 0.1 * extra)
    starts = [None] * len(toks)
    for blk in sm_.get_matching_blocks():
        for k in range(blk.size):
            starts[blk.a + k] = words[blk.b + k][1]
    # fill unmatched words by spreading them between their matched neighbours
    known = [i for i, x in enumerate(starts) if x is not None]
    if not known:
        return score, even_times(toks, audio)
    for i in range(len(toks)):
        if starts[i] is None:
            lo = max([k for k in known if k < i], default=None)
            hi = min([k for k in known if k > i], default=None)
            a0 = starts[lo] if lo is not None else 0.0
            a1 = starts[hi] if hi is not None else dur
            n0 = lo if lo is not None else -1
            n1 = hi if hi is not None else len(toks)
            starts[i] = a0 + (a1 - a0) * (i - n0) / (n1 - n0)
    ends = [min(starts[i + 1], starts[i] + 0.9) if i + 1 < len(toks) else min(dur, starts[i] + 0.9)
            for i in range(len(toks))]
    return score, [(float(a), float(max(a + 0.05, b))) for a, b in zip(starts, ends)]


def even_times(toks, audio):
    d = len(audio) / SR
    return [(d * i / len(toks), d * (i + 1) / len(toks)) for i in range(len(toks))]


def finish_beat(audio, times, pl, rate, pitch_up, default_voice, cfg):
    """One beat's take -> trimmed audio at SR with word timings."""
    if rate != SR or pitch_up != 1.0:
        # pitch_up > 1 plays the take faster with the pitch rising, like the trend's narrators
        # (the voice sped up 1.3-1.4x in an editor without "keep pitch")
        audio = play_faster(audio, rate, pitch_up)
        times = [(float(a_) / pitch_up, float(b_) / pitch_up) for a_, b_ in times]
    # trim leading/trailing silence so beats flow straight into each other, like the format's narrators
    env = np.abs(audio)
    thr = max(env.max() * 0.01, 1e-4) if len(env) else 1e-4
    nz = np.where(env > thr)[0]
    lead = max(0, (nz[0] if len(nz) else 0) - int(0.06 * SR))
    tail = min(len(audio), (nz[-1] if len(nz) else len(audio)) + int(float(cfg.get("beat_tail", 0.06)) * SR))
    audio = audio[lead:tail]
    off = lead / SR
    words = []
    for k, tok in enumerate(pl["toks"]):
        s, e = times[min(k, len(times) - 1)] if times else (0, len(audio) / SR)
        words.append({"w": tok, "s": max(0.0, s - off), "e": max(0.0, e - off)})
    audio, words = emphasize(audio, words, cfg)
    return {"audio": audio, "words": words, "voice": pl["voice"],
            "speaker": pl["who"] if pl["voice"] != default_voice else None, "n_tts": len(pl["tts"].split())}


def soften_melody(audio, rate, toks, times, cfg):
    """Kokoro gives nearly every sentence the same tune (start high, fall ~9 semitones), which is what makes a
    narrator sound robotic (Dec 19, 2026: 82% alike sentence to sentence; a human storyteller ~10%). Take out
    part of each sentence's falling trend with Praat's pitch-synchronous resynthesis (timing and voice kept):
    melody_soften = how much of the trend goes (0 = off), melody_range scales what's left around it."""
    k = float(cfg.get("melody_soften", 0.0))
    if k <= 0 or len(audio) < rate * 0.3 or not times:
        return audio
    try:
        import parselmouth
        from parselmouth.praat import call
    except ImportError:
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages",
                            "praat-parselmouth"], check=True, capture_output=True)
            import parselmouth
            from parselmouth.praat import call
        except Exception:
            print("  (melody softening skipped: praat-parselmouth isn't installed)", flush=True)
            return audio
    rng = float(cfg.get("melody_range", 1.0))
    try:
        snd = parselmouth.Sound(audio.astype(np.float64), sampling_frequency=rate)
        man = call(snd, "To Manipulation", 0.01, 70, 400)
        pt = call(man, "Extract pitch tier")
        n = int(call(pt, "Get number of points"))
        if n < 4:
            return audio
        ts = np.array([call(pt, "Get time from index", i) for i in range(1, n + 1)])
        fs = np.array([call(pt, "Get value at index", i) for i in range(1, n + 1)])
        med = float(np.median(fs))
        st = 12 * np.log2(fs / med)
        new = st.copy()
        sents, cur = [], []
        for tok, (s_, e_) in zip(toks, times):
            cur.append((s_, e_))
            if re.search(r"[.!?][\"')]*$", tok.replace("*", "")):
                sents.append(cur)
                cur = []
        if cur:
            sents.append(cur)
        for sen in sents:
            m = (ts >= sen[0][0] - 0.02) & (ts <= sen[-1][1] + 0.05)
            if m.sum() < 4:
                continue
            a, b = np.polyfit(ts[m], st[m], 1)
            trend = a * ts[m] + b
            new[m] = trend.mean() + (1 - k) * (trend - trend.mean()) + rng * (st[m] - trend)
        tier = call("Create PitchTier", "x", snd.xmin, snd.xmax)
        for t, v in zip(ts, new):
            call(tier, "Add point", float(t), float(med * 2 ** (v / 12)))
        call([tier, man], "Replace pitch tier")
        y = np.asarray(call(man, "Get resynthesis (overlap-add)").values[0], np.float32)
    except Exception as e:  # never lose a take over it
        print(f"  (melody softening skipped: {str(e)[:80]})", flush=True)
        return audio
    return y[:len(audio)] if len(y) >= len(audio) else np.pad(y, (0, len(audio) - len(y)))


def play_faster(audio, rate, f=1.0):
    """Resample `audio` (at `rate`) to SR as if played f times faster: tempo and pitch both rise by f."""
    n = int(len(audio) * SR / (rate * f))
    return np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio).astype(np.float32)


HUSS_RE = re.compile(r"^\s*(?:huss[.!,]?\s*)+$", re.I)
_CHANT = {}


def split_units(au, k):
    """Cut a take of k quick words ("Huss! Huss! Huss!") into its k syllables: find the k vowels (low band),
    then cut each gap after the hiss of the 's' (high band) and before the next 'h', so no unit loses a letter."""
    from scipy.signal import butter, sosfilt
    w = int(0.01 * SR)
    sm_ = lambda x: np.sqrt(np.convolve(x ** 2, np.ones(w) / w, mode="same"))  # noqa: E731
    lo = sm_(sosfilt(butter(4, [150, 1200], "bandpass", fs=SR, output="sos"), au))
    hi = sm_(sosfilt(butter(4, 3500, "highpass", fs=SR, output="sos"), au))
    tot = sm_(au)
    on = lo > lo.max() * 0.3
    segs, i = [], 0
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and on[j]:
                j += 1
            if segs and i - segs[-1][1] < int(0.03 * SR):
                segs[-1] = (segs[-1][0], j)
            else:
                segs.append((i, j))
            i = j
        else:
            i += 1
    segs = sorted(sorted(segs, key=lambda g: g[0] - g[1])[:k])
    if len(segs) < k:  # fall back to equal parts
        act = np.where(tot > tot.max() * 0.03)[0]
        a0, a1 = (act[0], act[-1]) if len(act) else (0, len(au) - 1)
        bounds = [(int(a0 + (a1 - a0) * j / k), int(a0 + (a1 - a0) * (j + 1) / k)) for j in range(k)]
    else:  # each word = its breathy 'h' + vowel + the hiss of its 's', nothing of its neighbours
        bounds, prev = [], 0
        for j in range(k):
            v0, v1 = segs[j]
            lim = segs[j + 1][0] if j < k - 1 else len(au)
            m = v1 + int(np.argmax(hi[v1:max(v1 + 1, min(lim, v1 + int(0.16 * SR)))]))
            e = m
            while e < lim - 1 and hi[e] > 0.15 * hi[m]:
                e += 1
            st = v0
            while st > prev and (tot[st] > 0.03 * tot.max() or hi[st] > 0.08 * hi.max()):
                st -= 1
            bounds.append((st, min(len(au), e + int(0.01 * SR))))
            prev = e
    units = []
    for j in range(k):
        u = au[max(0, bounds[j][0] - int(0.005 * SR)):bounds[j][1]].copy()
        if j == k - 1:
            u = u[:int(0.42 * SR)]  # the last 's' can trail on; keep it a short hiss
        f = min(len(u) // 2, int(0.008 * SR))
        if f:
            u[:f] *= np.linspace(0, 1, f)
            u[-f:] *= np.linspace(1, 0, f)
        units.append(u)
    return units


def _lpc(seg, order):
    from scipy.linalg import solve_toeplitz
    r = np.correlate(seg, seg, "full")[len(seg) - 1:len(seg) + order]
    if r[0] <= 1e-9:
        return None
    r[0] *= 1.0001
    return np.concatenate([[1.0], solve_toeplitz(r[:order], -r[1:order + 1])])


def whisper(x, rng, order=22):
    """The same mouth shape with no vocal cords: re-excite the voice's vocal-tract filter (LPC) with noise."""
    from scipy.signal import lfilter
    fr = int(0.024 * SR)
    hop, win = fr // 4, np.hanning(fr)
    out, nz = np.zeros(len(x) + fr), rng.standard_normal(len(x) + fr)
    for i in range(0, max(1, len(x) - fr), hop):
        seg = x[i:i + fr] * win
        if np.sqrt(np.mean(seg ** 2)) < 1e-5:
            continue
        a = _lpc(seg, order)
        if a is None or not np.all(np.isfinite(a)):
            continue
        g = np.sqrt(np.mean(lfilter(a, [1], seg) ** 2))
        y = lfilter([1], a, nz[i:i + fr] * g)
        if not np.all(np.isfinite(y)) or np.abs(y).max() > 50 * (np.abs(seg).max() + 1e-6):
            continue
        out[i:i + fr] += y * win
    return (out[:len(x)] / 1.5).astype(np.float32)


def panted(u, rng, breath, voice, pitch, length):
    """One huss as a real exhale: mostly air (the voice whispered through the same mouth shape) with a
    little voice under it, a hard puff at the start like a boxer's exhale, chest weight, a clipped 's'."""
    from scipy.signal import butter, sosfilt
    rms = lambda z: float(np.sqrt(np.mean(z ** 2) + 1e-12))  # noqa: E731
    u = np.interp(np.linspace(0, len(u) - 1, int(len(u) / pitch)), np.arange(len(u)), u).astype(np.float32)
    w = whisper(u, rng)
    w *= rms(u) / (rms(w) + 1e-9)
    y = voice * u + breath * w
    puff = sosfilt(butter(2, [400, 3500], "bandpass", fs=SR, output="sos"), rng.standard_normal(int(0.05 * SR)))
    puff = puff * np.exp(-np.arange(len(puff)) / (0.012 * SR)) * rms(y) * 2.2 / (rms(puff) + 1e-9)
    y[:len(puff)] += puff[:len(y)].astype(np.float32)
    y = y + 0.5 * sosfilt(butter(2, [110, 320], "bandpass", fs=SR, output="sos"), y)
    y = y[:min(len(y), int(length * SR))].astype(np.float32)
    f = min(len(y) // 2, int(0.03 * SR))
    y[-f:] *= np.linspace(1, 0, f) ** 2
    return y


_HUSS_SAMPLE = {}


def huss_sample(cfg):
    """The trend's real huss (config huss_sample -> assets/sfx/huss.json): trios of breathy exhales with
    the time each huss starts. None when not set or not loadable (the synthetic huss is used instead)."""
    p = cfg.get("huss_sample")
    if not p:
        return None
    if p not in _HUSS_SAMPLE:
        try:
            import soundfile as sf
            from math import gcd
            from scipy.signal import resample_poly
            meta = json.loads((ROOT / p).read_text())
            trios = []
            for t in meta["trios"]:
                x, r = sf.read(str((ROOT / p).parent / t["file"]), dtype="float32")
                x = x.mean(1) if x.ndim > 1 else x
                g = gcd(int(r), SR)
                trios.append((resample_poly(x, SR // g, int(r) // g).astype(np.float32), [float(o) for o in t["onsets"]]))
            _HUSS_SAMPLE[p] = trios
        except Exception as e:  # keep rendering with the synthetic huss
            print(f"  (huss sample unavailable, using the synthetic huss: {e})", flush=True)
            _HUSS_SAMPLE[p] = None
    return _HUSS_SAMPLE[p]


def sampled_chant(trios, text, cfg, variant, voice):
    """One trio of the real huss per 'Huss. Huss. Huss.' beat, with its own fast rhythm (~0.2 s apart),
    each trio starting on the music's beat and taking two beats; the next chant beat uses the other trio."""
    n_h = max(1, len(re.findall(r"huss", text, re.I)))
    beat = 60.0 / float(cfg.get("huss_bpm", 128))
    toks = clean_words(text) or ["Huss."] * n_h
    pieces, words = [], []
    for k in range(n_h):
        j, pos = divmod(k, 3)
        x, on = trios[(variant + j) % len(trios)]
        a0 = int(max(0.0, on[pos] - 0.012) * SR)
        a1 = int((on[pos + 1] - 0.012) * SR) if pos + 1 < len(on) else len(x)
        at = j * 2 * beat + (on[pos] - on[0])
        pieces.append((at, x[a0:a1]))
        words.append({"w": toks[min(k, len(toks) - 1)], "s": at, "e": at + (a1 - a0) / SR})
    out = np.zeros(int(max(at + len(u) / SR for at, u in pieces) * SR) + 1, np.float32)
    for at, u in pieces:
        s0 = int(at * SR)
        out[s0:s0 + len(u)] += u[:len(out) - s0]
    return {"audio": out, "words": words, "voice": voice, "speaker": None, "n_tts": n_h, "chant": beat,
            "spacing": beat * 2 / 3, "sampled": True}


def huss_chant(narr, text, cfg, variant, voice):
    """'Huss. Huss. Huss.' the way the trend does it: short, breathy, chesty exhales, panted fast and
    tired (each one a little lower and different), locked to the music: huss_spacing "triplet" puts three
    in two beats of the hype beat, "eighth" three in one and a half."""
    trios = huss_sample(cfg)
    if trios:
        return sampled_chant(trios, text, cfg, variant, voice)
    n_h = max(1, len(re.findall(r"huss", text, re.I)))
    beat = 60.0 / float(cfg.get("huss_bpm", 128))
    spacing = {"triplet": beat * 2 / 3, "eighth": beat / 2, "quarter": beat}.get(cfg.get("huss_spacing", "triplet"), beat * 2 / 3)
    f = float(cfg.get("pitch_up", 1.0))
    sp = float(cfg.get("huss_speed", 1.2))
    if sp not in _CHANT:
        au = narr.say("Huss! Huss! Huss!", speed=sp)
        _CHANT[sp] = split_units(play_faster(au, narr.rate, f), 3)
    units = _CHANT[sp]
    rng = np.random.default_rng(4100 + variant)
    falls, gains = (1.0, 0.96, 0.92), (1.0, 0.8, 1.08)
    toks = clean_words(text) or ["Huss."] * n_h
    length = float(cfg.get("huss_len", 0.2))
    out = np.zeros(int(((n_h - 1) * spacing + 0.04 + length) * SR) + 1, np.float32)
    words = []
    for k in range(n_h):
        pitch = falls[k % 3] * (0.98 if variant % 2 else 1.0) * (1 + rng.uniform(-0.025, 0.025))
        u = panted(units[(k + variant) % 3], rng, float(cfg.get("huss_breath", 0.8)), float(cfg.get("huss_voice", 0.35)),
                   pitch, length * (1.15 if k % 3 == 2 else 1.0)) * gains[k % 3] * (1 + rng.uniform(-0.06, 0.06))
        at = k * spacing + (rng.uniform(0, 0.012) if k else 0.0)
        s0 = int(at * SR)
        e = min(len(u), len(out) - s0)
        out[s0:s0 + e] += u[:e]
        words.append({"w": toks[min(k, len(toks) - 1)], "s": at, "e": at + len(u) / SR})
    return {"audio": out, "words": words, "voice": voice, "speaker": None, "n_tts": n_h, "chant": beat,
            "spacing": spacing}


_ASR = {"rec": None, "tried": False}


def asr_rec():
    """The speech recogniser (loaded once), or None if it can't load."""
    if not _ASR["tried"]:
        _ASR["tried"] = True
        try:
            import asr
            _ASR["rec"] = asr.recognizer()
        except Exception as e:  # no recogniser: keep the first take
            print(f"  (retake check off: {e})", flush=True)
    return _ASR["rec"]


def heard_ratio(audio, rate, text):
    """How much of `text` a speech recogniser hears in `audio` (1.0 = every word). None if unavailable."""
    import difflib
    rec = asr_rec()
    if rec is None or not len(audio):
        return None
    a16 = np.interp(np.linspace(0, len(audio) - 1, int(len(audio) * 16000 / rate)), np.arange(len(audio)),
                    audio).astype(np.float32)
    st = rec.create_stream()
    st.accept_waveform(16000, a16)
    rec.decode_stream(st)
    norm = lambda t: re.sub(r"[^a-z0-9' ]", " ", t.lower().replace("-", " ")).split()  # noqa: E731
    sm_ = difflib.SequenceMatcher(None, norm(text), norm(st.result.text))
    # every extra word the recogniser hears (a stutter, a doubled syllable) costs 0.1, so one stutter in a
    # long paragraph still triggers a retake
    extra = sum(j2 - j1 for op, i1, i2, j1, j2 in sm_.get_opcodes() if op == "insert")
    return max(0.0, sm_.ratio() - 0.1 * extra)


def take(narr, sm, tts, speed, styles, voice, cfg):
    """Voice one line; if the recogniser can't follow it (a slurred or garbled phrase), record it again
    at a slightly different pace and keep the clearest take."""
    def once(sp):
        if narr.timed:
            return narr.say_timed(tts, speed=sp)
        au = narr.say(tts, speed=sp)
        return au, sm.align_words(au, narr.rate, tts.split(), sm.word_weights(narr, tts.split()))
    best = once(speed)
    if not cfg.get("retakes", True) or len(tts.split()) < 3:
        return best
    score = heard_ratio(best[0], narr.rate, tts)
    if score is None or score >= float(cfg.get("retake_below", 0.9)):
        return best
    first = score
    for sp in (speed * 0.93, speed * 1.06, speed * 0.88):
        alt = once(sp)
        sc = heard_ratio(alt[0], narr.rate, tts)
        if sc is not None and sc > score + 0.02:
            best, score = alt, sc
        if score >= 0.95:
            break
    print(f"  retake: {tts[:50]!r} {first:.2f} -> {score:.2f}", flush=True)
    return best


def emphasize(audio, words, cfg):
    """Storyteller emphasis on *starred* words: a short beat of silence before the word and a
    little more volume on it, the way a narrator leans on the key word."""
    pause = float(cfg.get("emphasis_pause", 0.0))
    gain = float(cfg.get("emphasis_gain", 1.2))
    marks = [k for k, w in enumerate(words) if "*" in w["w"]]
    if not marks or not len(audio):
        return audio, words
    pieces, last, shift = [], 0, 0.0
    words = [dict(w) for w in words]
    for k in marks:
        a = int(words[k]["s"] * SR)
        b = min(len(audio), int(words[k]["e"] * SR) + int(0.04 * SR))
        if pause > 0 and k > 0 and a > last:
            pieces.append(audio[last:a])
            pieces.append(np.zeros(int(pause * SR), np.float32))
            for j in range(k, len(words)):
                words[j]["s"] += pause
                words[j]["e"] += pause
            last = a
        if b > a:
            seg = audio[a:b].copy()
            ramp = np.minimum(1.0, np.minimum(np.arange(len(seg)), np.arange(len(seg))[::-1]) / (0.03 * SR))
            audio = audio.copy()
            audio[a:b] = seg * (1 + (gain - 1) * ramp)
    pieces.append(audio[last:])
    return np.concatenate(pieces).astype(np.float32), words


def voice_chain(x):
    """Make the narration sit loud and clear on a phone: trim lows, add presence, compress."""
    try:
        from scipy.signal import butter, sosfilt
        x = sosfilt(butter(2, 90, "highpass", fs=SR, output="sos"), x)
        x = x + 0.35 * sosfilt(butter(2, [2200, 5200], "bandpass", fs=SR, output="sos"), x)
    except Exception:
        pass
    # compressor: 3:1 above -20 dB of peak, 5 ms attack, 120 ms release
    peak = float(np.abs(x).max()) or 1.0
    x = x / peak
    env = np.sqrt(np.convolve(x * x, np.ones(int(0.01 * SR)) / int(0.01 * SR), mode="same")) + 1e-6
    thr, ratio = 0.1, 3.0
    g = np.where(env > thr, (thr / env) ** (1 - 1 / ratio), 1.0)
    try:
        from scipy.signal import lfilter
        att, rel = 1 - math.exp(-1 / (0.005 * SR)), 1 - math.exp(-1 / (0.12 * SR))
        g = lfilter([rel], [1, -(1 - rel)], g)  # smooth (release-weighted)
    except Exception:
        pass
    y = x * g
    return (y / (np.abs(y).max() or 1) * 0.95).astype(np.float32)


# ----------------------------------------------------------------------------- audio synthesis

def _env(n, a=0.005, d=0.2, sr=SR):
    t = np.arange(n) / sr
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / max(d, 1e-4))


def _noise(n, rng):
    return rng.uniform(-1, 1, n).astype(np.float32)


def _lowpass(x, k):
    """One-pole low-pass, k in (0,1]: smaller = darker."""
    y = np.empty_like(x)
    acc = 0.0
    # vectorised through cumulative filter in chunks would be faster; sizes are small for sfx
    for i in range(len(x)):
        acc += k * (x[i] - acc)
        y[i] = acc
    return y


def _lp_fast(x, k):
    from scipy.signal import lfilter  # scipy ships with most images; fall back below
    return lfilter([k], [1, -(1 - k)], x).astype(np.float32)


def lowpass(x, k):
    try:
        return _lp_fast(x, k)
    except Exception:
        return _lowpass(x, k)


def sfx(name, rng):
    """A sound effect by name. Real mastered sounds from the CC0 kit in assets/sfx/kit (tools/sfx_kit.py) when
    one is mapped; the synthesized versions below only for unmapped names or with RAWCUT_SYNTH_SFX=1."""
    try:
        import sfx_kit
        real = sfx_kit.legacy(name, rng, SR)
        if real is not None:
            return real
    except Exception as e:  # never let a sound break a render
        print(f"  (sound library unavailable: {e})", flush=True)
    n = lambda s: int(SR * s)  # noqa: E731
    t = lambda s: np.arange(n(s)) / SR  # noqa: E731
    if name == "whoosh":
        x = _noise(n(0.42), rng)
        sweep = np.linspace(0.02, 0.35, len(x)) ** 1.5
        y = np.zeros_like(x)
        acc = 0.0
        for i in range(len(x)):
            acc += sweep[i] * (x[i] - acc)
            y[i] = acc
        return y * np.sin(np.linspace(0, math.pi, len(x))) * 0.5
    if name in ("ding", "bell"):
        tt = t(1.4 if name == "bell" else 0.9)
        f = 1320 if name == "ding" else 660
        return (np.sin(2 * math.pi * f * tt) + 0.4 * np.sin(2 * math.pi * f * 2.76 * tt)) * _env(len(tt), 0.002, 0.35 if name == "ding" else 0.6) * 0.45
    if name in ("thud", "knock", "slam"):
        tt = t(0.35)
        f = 70 * np.exp(-tt * 8) + 45
        y = np.sin(2 * math.pi * np.cumsum(f) / SR) * _env(len(tt), 0.002, 0.12)
        y += lowpass(_noise(len(tt), rng), 0.08) * _env(len(tt), 0.001, 0.04) * 0.8
        if name == "knock":
            y2 = np.zeros(n(0.6))
            for k in range(3):
                s0 = int(k * 0.17 * SR)
                y2[s0:s0 + len(y)] += y[:len(y2) - s0] * 0.7
            return y2
        return y * (1.2 if name == "slam" else 0.9)
    if name == "crunch":
        x = _noise(n(0.35), rng)
        mask = (rng.random(len(x)) < 0.08).astype(np.float32)
        return lowpass(x * mask * 3, 0.5) * _env(len(x), 0.001, 0.12) * 0.8
    if name == "boom":
        tt = t(1.6)
        f = 55 * np.exp(-tt * 2) + 28
        y = np.sin(2 * math.pi * np.cumsum(f) / SR) * _env(len(tt), 0.003, 0.6)
        y += lowpass(_noise(len(tt), rng), 0.03) * _env(len(tt), 0.002, 0.5) * 1.5
        return y * 0.9
    if name == "door":
        a = sfx("thud", rng)
        tt = t(0.5)
        creak = np.sin(2 * math.pi * (300 + 80 * np.sin(tt * 30)) * tt) * _env(len(tt), 0.05, 0.25) * 0.15
        return np.concatenate([creak, a])
    if name == "alarm":
        tt = t(1.6)
        f = np.where((tt * 2.5) % 1 < 0.5, 880, 660)
        return np.sign(np.sin(2 * math.pi * np.cumsum(f) / SR)) * 0.12 * np.minimum(1, (1.6 - tt) * 4)
    if name == "magic":
        y = np.zeros(n(1.2))
        for k, f in enumerate((880, 1109, 1319, 1760, 2217, 2637)):
            s0 = int(k * 0.08 * SR)
            tt = t(0.7)
            seg = np.sin(2 * math.pi * f * tt) * _env(len(tt), 0.002, 0.25) * 0.18
            y[s0:s0 + len(seg)] += seg[:len(y) - s0]
        return y
    if name == "pop":
        tt = t(0.12)
        return np.sin(2 * math.pi * (900 - 4000 * tt) * tt) * _env(len(tt), 0.001, 0.03) * 0.6
    if name == "cash":
        a, b2 = sfx("ding", rng), sfx("ding", rng)
        y = np.zeros(len(a) + n(0.12))
        y[:len(a)] += a
        y[n(0.12):] += b2 * 0.8
        return y
    if name == "heartbeat":
        y = np.zeros(n(0.9))
        tt = t(0.15)
        beat = np.sin(2 * math.pi * 55 * tt) * _env(len(tt), 0.002, 0.05)
        for s0 in (0, int(0.22 * SR)):
            y[s0:s0 + len(beat)] += beat * (1 if s0 == 0 else 0.7)
        return y * 1.2
    if name == "footsteps":
        y = np.zeros(n(1.4))
        st = lowpass(_noise(n(0.08), rng), 0.15) * _env(n(0.08), 0.001, 0.02)
        for k in range(4):
            s0 = int(k * 0.33 * SR)
            y[s0:s0 + len(st)] += st * 1.6
        return y
    if name == "glitch":
        x = _noise(n(0.35), rng)
        q = np.round(x * 3) / 3
        return q * (np.sin(t(0.35) * 90) > 0) * 0.25
    if name == "splash":
        x = _noise(n(0.8), rng)
        return lowpass(x, 0.25) * _env(len(x), 0.005, 0.25) * 0.7
    if name == "riser":
        tt = t(1.8)
        x = _noise(len(tt), rng)
        y = np.zeros_like(x)
        acc = 0.0
        k = np.linspace(0.01, 0.5, len(x))
        for i in range(len(x)):
            acc += k[i] * (x[i] - acc)
            y[i] = acc
        return y * np.linspace(0, 0.6, len(x)) + np.sin(2 * math.pi * np.cumsum(200 + 600 * tt / 1.8) / SR) * 0.06 * tt
    if name == "zap":
        tt = t(0.4)
        return np.sign(np.sin(2 * math.pi * (1200 - 2500 * tt) * tt)) * _env(len(tt), 0.001, 0.12) * 0.2
    if name == "cheer_crowd":
        x = _noise(n(2.0), rng)
        return lowpass(x, 0.18) * np.sin(np.linspace(0, math.pi, len(x))) * 0.45
    if name == "gasp_hit":
        return np.concatenate([sfx("boom", rng)[: n(0.9)] * 0.7])
    if name == "huss":  # three hard training breaths, in rhythm
        y = np.zeros(n(1.35))
        for k in range(3):
            x = _noise(n(0.26), rng)
            br = (lowpass(x, 0.22) - lowpass(x, 0.03)) * _env(n(0.26), 0.02, 0.12)
            s0 = int(k * 0.42 * SR)
            y[s0:s0 + len(br)] += br * (1.5 - 0.15 * k)
        return y
    if name == "tick":
        y = np.zeros(n(2.0))
        c = sfx("pop", rng) * 0.4
        for k in range(4):
            s0 = int(k * 0.5 * SR)
            y[s0:s0 + len(c)] += c
        return y
    return np.zeros(1)


NOTE = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}


def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


MOOD_MUSIC = {
    # bpm, root midi, chord progression (semitone offsets of chord roots + quality), pluck pattern, drums
    "mystery": (84, 57, [(0, "m"), (5, "m"), (8, "M"), (7, "M")], "arp", False),
    "horror": (66, 50, [(0, "m"), (1, "M"), (0, "m"), (6, "dim")], "sparse", False),
    "sad": (70, 57, [(0, "m"), (8, "M"), (5, "m"), (7, "M")], "arp", False),
    "epic": (96, 50, [(0, "m"), (8, "M"), (10, "M"), (0, "m")], "pulse", True),
    "playful": (116, 60, [(0, "M"), (7, "M"), (9, "m"), (5, "M")], "bounce", True),
    "wholesome": (100, 60, [(0, "M"), (5, "M"), (9, "m"), (7, "M")], "arp", False),
}


def chord_notes(root, q):
    return {"m": [0, 3, 7], "M": [0, 4, 7], "dim": [0, 3, 6]}[q]


INTEN_RES = 10  # music energy points per second: a "stop" or "up" lands within 0.1 s of its beat


def hype_beat(dur, seed, intensity):
    """Phonk-style training beat: 808 kick and slide bass, clap, rolling hats, a cowbell riff (minor)."""
    rng = np.random.default_rng(seed)
    bpm = 128
    beat = 60.0 / bpm
    n = int(dur * SR) + SR
    out = np.zeros(n, np.float32)
    root = 41  # F
    riff = [12, 15, 12, 10, 12, 15, 17, 15, 12, 15, 12, 10, 8, 10, 7, 10]
    bass_roots = [0, 0, -4, -2]
    step = beat / 4
    nsteps = int(dur / step) + 4

    def put(sig, at):
        s0 = int(at * SR)
        e = min(len(sig), n - s0)
        if e > 0:
            out[s0:s0 + e] += sig[:e]
    for i in range(nsteps):
        t0 = i * step
        bar, pos = divmod(i, 16)
        if pos in (0, 6, 10):  # 808 with a pitch drop
            tt = np.arange(int(0.55 * SR)) / SR
            f = midi_hz(root + bass_roots[bar % 4]) * (1 + 1.5 * np.exp(-tt * 30))
            put(np.tanh(2.2 * np.sin(2 * math.pi * np.cumsum(f) / SR)) * _env(len(tt), 0.002, 0.35) * 0.32, t0)
        if pos in (4, 12):  # clap
            x = _noise(int(0.16 * SR), rng)
            put((x - lowpass(x, 0.08)) * _env(len(x), 0.001, 0.06) * 0.22, t0)
        if pos % 2 == 0 or rng.random() < 0.25:  # hats, with rolls
            x = _noise(int(0.03 * SR), rng)
            put((x - lowpass(x, 0.3)) * _env(len(x), 0.0005, 0.012) * (0.08 if pos % 4 else 0.11), t0)
        if bar % 2 == 1 or bar >= 2:  # cowbell riff from bar 2
            m = root + 24 + riff[pos]
            tt = np.arange(int(0.18 * SR)) / SR
            cb = (np.sign(np.sin(2 * math.pi * midi_hz(m) * tt)) + np.sign(np.sin(2 * math.pi * midi_hz(m) * 1.48 * tt))) * 0.5
            cb = cb - lowpass(cb, 0.05)
            put(cb * _env(len(tt), 0.001, 0.06) * 0.05, t0)
    ii = np.interp(np.arange(n) / SR, np.arange(len(intensity)) / INTEN_RES, intensity)
    return (out * ii).astype(np.float32)


def music(mood, dur, seed, intensity):
    """Procedural background score. intensity: INTEN_RES values per second (0..1.5) to ride the energy."""
    if mood == "hype":
        return hype_beat(dur, seed, intensity)
    rng = np.random.default_rng(seed)
    bpm, root, prog, pat, drums = MOOD_MUSIC.get(mood, MOOD_MUSIC["mystery"])
    n = int(dur * SR) + SR
    out = np.zeros(n, np.float32)
    beat = 60.0 / bpm
    bar = beat * 4
    nbars = int(dur / bar) + 2
    tpad = np.arange(int(bar * SR)) / SR
    for b in range(nbars):
        r, q = prog[b % len(prog)]
        s0 = int(b * bar * SR)
        if s0 >= n:
            break
        seg = np.zeros(len(tpad), np.float32)
        for iv in chord_notes(r, q):
            f = midi_hz(root + r + iv - 12)
            for det in (-0.12, 0.0, 0.11):
                ph = 2 * math.pi * f * (1 + det / 100) * tpad + rng.random() * 6
                seg += (2 * ((f * tpad + ph / 6.283) % 1) - 1).astype(np.float32) * 0.03
        seg = lowpass(seg, 0.035 if mood in ("horror", "sad", "mystery") else 0.06)
        fade = np.minimum(1, np.minimum(tpad / 0.35, (bar - tpad) / 0.35))
        e = min(len(seg), n - s0)
        out[s0:s0 + e] += (seg * fade)[:e] * 1.4
        # bass
        bf = midi_hz(root + r - 24)
        for k in range(4 if pat != "sparse" else 1):
            bs = s0 + int(k * beat * SR)
            tt = np.arange(int(beat * SR * 0.95)) / SR
            note = np.sin(2 * math.pi * bf * tt) * _env(len(tt), 0.01, beat * 0.6) * 0.16
            e = min(len(note), n - bs)
            if e > 0:
                out[bs:bs + e] += note[:e]
        # plucks
        notes = [root + r + iv for iv in chord_notes(r, q)] + [root + r + 12]
        steps = {"arp": 8, "bounce": 8, "pulse": 8, "sparse": 2}[pat]
        for k in range(steps):
            if pat == "sparse" and rng.random() < 0.4:
                continue
            ps = s0 + int(k * bar / steps * SR)
            m = notes[(k if pat != "bounce" else (0, 2, 1, 3, 2, 1, 3, 2)[k]) % len(notes)] + (12 if pat == "sparse" else 0)
            f = midi_hz(m)
            tt = np.arange(int(0.6 * SR)) / SR
            pl = (np.sin(2 * math.pi * f * tt) + 0.3 * np.sin(4 * math.pi * f * tt)) * _env(len(tt), 0.003, 0.18 if pat != "sparse" else 0.5)
            amp = 0.07 if pat != "pulse" else 0.05
            e = min(len(pl), n - ps)
            if e > 0:
                out[ps:ps + e] += pl[:e] * amp
        if drums:
            for k in range(4):
                ks = s0 + int(k * beat * SR)
                tt = np.arange(int(0.25 * SR)) / SR
                kick = np.sin(2 * math.pi * np.cumsum(60 * np.exp(-tt * 20) + 45) / SR) * _env(len(tt), 0.001, 0.09) * 0.35
                e = min(len(kick), n - ks)
                if e > 0 and (k % 2 == 0 or mood == "epic"):
                    out[ks:ks + e] += kick[:e]
                hs = ks + int(beat * SR / 2)
                hat = _noise(int(0.04 * SR), rng) * _env(int(0.04 * SR), 0.001, 0.01) * 0.05
                e = min(len(hat), n - hs)
                if e > 0:
                    out[hs:hs + e] += hat[:e]
    if mood == "horror":
        tt = np.arange(n) / SR
        out += np.sin(2 * math.pi * 41.2 * tt) * 0.05 * (0.6 + 0.4 * np.sin(tt * 0.3))
    # ride the energy curve
    ii = np.interp(np.arange(n) / SR, np.arange(len(intensity)) / INTEN_RES, intensity)
    return (out * ii).astype(np.float32)


# ----------------------------------------------------------------------------- timeline

def build_timeline(story, voiced):
    gap = float(load_cfg().get("beat_gap", 0.1))
    t = 0.35  # a breath before the first word, on a moving shot
    beats = []
    for i, (beat, v) in enumerate(zip(story["beats"], voiced)):
        dur = len(v["audio"]) / SR
        hold = float(beat.get("hold", 0))
        if beat.get("pause"):
            hold += float(beat["pause"])
        if v.get("chant"):  # land the chant on the music's beat; the next line starts on the beat after it
            step = v["chant"]
            t = math.ceil((t - 0.04) / step) * step
            start = t
            end = t + math.ceil((v["n_tts"] * v.get("spacing", step) - 0.02) / step) * step + hold
            beats.append({"i": i, "start": start, "end": end, "voice_start": start, "dur": end - start,
                          "words": [{"w": w["w"], "s": start + w["s"], "e": start + w["e"]} for w in v["words"]],
                          "speaker": None})
            t = end
            continue
        start = t
        end = t + dur + gap + hold
        beats.append({"i": i, "start": start, "end": end, "voice_start": start, "dur": end - start,
                      "words": [{"w": w["w"], "s": start + w["s"], "e": start + w["e"]} for w in v["words"]],
                      "speaker": v.get("speaker")})
        t = end
    total = t + float(story.get("tail", 0.25))
    return beats, total


# ----------------------------------------------------------------------------- scene state

class Stage:
    """Holds built sets and the cast's positions across beats."""

    def __init__(self, story, rend, seed):
        self.story, self.rend, self.seed = story, rend, seed
        self.sets, self.static, self.worlds = {}, {}, {}
        self.cast = {k: normalize_style(v) for k, v in story.get("cast", {}).items()}
        self.pos = {}

    def set(self, name):
        if name not in self.sets:
            spec = self.story.get("sets", {}).get(name, {"prefab": name})
            prefab = spec.get("prefab", name)
            b = build_set(self.rend, prefab if prefab in PREFABS else "void", seed=self.seed + seed_of(name) % 1000, opts=spec)
            self.sets[name] = b
            self.static[name] = self.rend.pack(b.items)
        return self.sets[name]

    def world(self, name):
        if name not in self.worlds:
            self.worlds[name] = phys.World(self.set(name))
        return self.worlds[name]


def plan_beats(story, stage, timeline):
    """Resolve every beat's set, cast placement, motion, faces, shot list and effects."""
    rng = np.random.default_rng(stage.seed)
    plans = []
    prev_set, prev_cast = None, []
    last_pos = {}
    shot_cycle = ["medium", "close", "wide", "two", "full", "low", "over", "close"]
    sc = 0
    for bi, (beat, tl) in enumerate(zip(story["beats"], timeline)):
        set_name = beat.get("set") or prev_set or list(story.get("sets", {"void": {}}).keys())[0]
        b = stage.set(set_name)
        if set_name != prev_set:
            last_pos = {k: v for k, v in last_pos.items() if False}
        raw = beat.get("cast")
        if raw is None:
            members = [dict(m, act=m.get("keep_act") or "idle", to=None) for m in prev_cast] if set_name == prev_set else []
        else:
            members = [parse_member(e) for e in (raw if isinstance(raw, list) else [raw])]
        resolved = []
        for m in members:
            who = m["who"]
            if who.startswith("crowd"):
                resolved.append(m)
                continue
            default = last_pos.get(who, (*b.spots.get("center")[:3], None))
            x, z, yaw = resolve_xz(m.get("at"), b, default[:3]) if m.get("at") else default[:3]
            m2 = dict(m)
            m2.pop("yprof", None)
            m2.update(x0=x, z0=z, yaw=float(m.get("yaw", yaw)))
            if "y" not in m2 and spot_y(m.get("at"), b):
                m2["y"] = spot_y(m.get("at"), b)
            if "y" not in m2 and not m.get("at") and default[3] is not None:
                m2["y"] = default[3]
            if m.get("to"):
                tx, tz, tyaw = resolve_xz(m["to"], b, (x, z, yaw))
                m2.update(x1=tx, z1=tz, yaw1=tyaw)
            else:
                m2.update(x1=x, z1=z, yaw1=m2["yaw"])
            resolved.append(m2)
        # physics: stand on real surfaces, never overlap people, furniture or walls
        world = stage.world(set_name)
        notes = []
        placed = []
        dyn = []
        named = [m for m in resolved if not m["who"].startswith("crowd")]
        for m in named:
            who = m["who"]
            size = float(m.get("size") or stage.cast.get(who, {}).get("size", 1.0))
            mode = phys.mode_of(m.get("act", "idle"))
            want = float(m.get("y", world.ground))
            yaw_f = m["yaw"]
            tgt = next((o for o in named if o["who"] == m.get("look")), None)
            if tgt is not None and tgt is not m:
                yaw_f = math.atan2(tgt["x0"] - m["x0"], tgt["z0"] - m["z0"])
            mover = math.hypot(m["x1"] - m["x0"], m["z1"] - m["z0"]) > 0.5
            body = phys.Body(who, m["x0"], m["z0"], yaw_f, size, mode)
            label = f"beat {bi + 1} {who}"
            phys.place(world, body, want, placed, notes, label)
            if mode == "sit" and want > world.ground + 0.5 and body.y < world.ground - 0.2 * size:
                # written as sitting up high on nothing: give them a chair to sit on
                cb = Builder(stage.rend, 0, {})
                cb.chair(body.x - math.sin(body.yaw) * 0.25, body.z - math.cos(body.yaw) * 0.25, yaw=body.yaw, col="#8a5a35")
                dyn.extend(cb.items)
                body.y = world.ground + 1.525 - 1.0 * size
                notes[:] = [n for n in notes if not n.startswith(label + ": sits on the floor")]
                notes.append(f"{label}: added a chair to sit on")
            low = body.y + (1.0 * size if mode == "sit" else 0.0)
            if mode != "air" and world.in_lava(low):
                got = phys.find_place(world, body, want, placed, max_r=4.0, lava_ok=False)
                if got:
                    notes.append(f"{label}: moved out of the lava onto something solid")
                    body.x, body.z, body.y = got
                else:
                    notes.append(f"{label}: stands in the lava (give them something to stand on)")
            m["x0"], m["z0"], m["y"] = body.x, body.z, body.y
            placed.append(body)
            if mover:
                walk_yaw = math.atan2(m["x1"] - m["x0"], m["z1"] - m["z0"])
                if mode == "air":
                    m["y_end"] = body.y
                else:
                    ys = phys.path_heights(world, m["x0"], m["z0"], m["x1"], m["z1"], body.y, size, walk_yaw)
                    end = phys.Body(who, m["x1"], m["z1"], m["yaw1"], size, "stand", ys[-1])
                    others = [o for o in placed if o is not body]
                    if (not world.body_clear(end.x, end.y, end.z, size, end.yaw)
                            or any(phys.clash(end, o) > 0.05 for o in others)):
                        got = phys.find_place(world, end, end.y, others, keep_level=end.y)
                        if got:
                            moved = math.hypot(got[0] - end.x, got[1] - end.z)
                            m["x1"], m["z1"] = got[0], got[1]
                            ys = phys.path_heights(world, m["x0"], m["z0"], m["x1"], m["z1"], body.y, size, walk_yaw)
                            end.x, end.z = m["x1"], m["z1"]
                            notes.append(f"{label}: walk ends {moved:.1f} aside so it doesn't end inside someone or something")
                    end.y = ys[-1]
                    m["yprof"], m["y_end"] = ys, ys[-1]
                    blockers = phys.path_problems(world, m["x0"], m["z0"], m["x1"], m["z1"], ys, size,
                                                  [o for o in placed if o.who != who])
                    if blockers:
                        notes.append(f"{label}: walks through {', '.join(blockers)} (change where they start or stop)")
                    placed.append(end)
            else:
                m["x1"], m["z1"], m["y_end"] = body.x, body.z, body.y
            last_pos[who] = (m["x1"], m["z1"], m["yaw1"], m["y_end"])
        # crowds keep clear of the named cast, its walking paths, furniture, walls and each other
        avoid = [phys.Body(o.who, o.x, o.z, o.yaw, o.size * 1.15, o.mode, o.y) for o in placed]
        for m in named:
            if m.get("yprof"):
                d = math.hypot(m["x1"] - m["x0"], m["z1"] - m["z0"])
                for k in range(1, int(d / 2.5) + 1):
                    u = k * 2.5 / d
                    avoid.append(phys.Body(m["who"], m["x0"] + (m["x1"] - m["x0"]) * u, m["z0"] + (m["z1"] - m["z0"]) * u,
                                           0.0, 1.0, "stand", m["y"]))
        extras = []
        for m in resolved:
            if not m["who"].startswith("crowd"):
                continue
            nmax = int(load_cfg().get("max_crowd", 36))
            nn = min(nmax, int(m["who"].split(":")[1]) if ":" in m["who"] else 12)
            cx, cz, cyaw = resolve_xz(m.get("at"), b, b.spots["back"][:3])
            if "yaw" in m:
                cyaw = float(m["yaw"])
            cy = float(m.get("y", spot_y(m.get("at"), b)))
            template = stage.cast.get(m.get("as")) if m.get("as") else None
            crng = np.random.default_rng(stage.seed + bi * 31 + nn)
            styles = []
            for k in range(nn):
                st = dict(template) if template else random_style(crng)
                if template and m.get("vary", True) and not st.get("extra"):
                    st["shirt"] = random_style(crng)["shirt"]
                if m.get("shirts") == "numbers" or st.get("shirt_text") == "#":
                    st["shirt_text"] = str(int(crng.integers(8, 99)))
                styles.append(st)
            spots_, skipped = phys.place_crowd(world, cx, cz, cy, cyaw, styles, avoid, crng, m.get("act", "idle"))
            for (x, z, y, yaw), st in zip(spots_, styles):
                extras.append({"style": st, "x": x, "z": z, "yaw": yaw, "act": m.get("act", "idle"),
                               "face": m.get("face", "neutral"), "phase": crng.random() * 6, "y": y})
                avoid.append(phys.Body("crowd", x, z, yaw, float(st.get("size", 1.0)), phys.mode_of(m.get("act", "idle")), y))
            if skipped:
                where = " outside the lava" if world.lava is not None else ""
                notes.append(f"beat {bi + 1} crowd: {skipped} of {nn} left out (no free space{where} near {m.get('at', 'back')})")
        cast = [m for m in resolved if not m["who"].startswith("crowd")]
        # faces: beat-level "face" map wins, else member token, else neutral (persist from previous beat)
        prev_faces = {m["who"]: m.get("face") for m in prev_cast}
        for m in cast:
            if "face" not in m:
                m["face"] = prev_faces.get(m["who"], "neutral") if raw is None else "neutral"
        # shots
        shots = beat.get("shot")
        shots = shots if isinstance(shots, list) else ([shots] if shots else [])
        main = (beat.get("who") if beat.get("who") in [m["who"] for m in cast] else None) or (cast[0]["who"] if cast else None)
        if not shots:
            cyc = shot_cycle[sc % len(shot_cycle)]
            sc += 1
            if tl["speaker"] and tl["speaker"] in [m["who"] for m in cast]:
                shots = [f"close:{tl['speaker']}"]
            elif not cast:
                shots = ["wide"]
            elif cyc in ("two", "over") and len(cast) >= 2:
                shots = [f"{cyc}:{cast[0]['who']},{cast[1]['who']}"]
            elif cyc in ("two", "over"):
                shots = [f"medium:{main}"]
            else:
                shots = [f"{cyc}:{main}" if cyc != "wide" else "wide"]
        maxlen = float(load_cfg().get("max_shot_seconds", 3.6))
        if len(shots) == 1 and tl["dur"] > maxlen:
            alt = _alt_shot(shots[0], cast, rng) if (cast or not extras) else ("crowd" if shots[0] != "crowd" else "wide")
            k = max(2, int(math.ceil(tl["dur"] / maxlen)))
            shots = [shots[0] if j % 2 == 0 else alt for j in range(k)]
        movers = {m["who"] for m in cast if math.hypot(m["x1"] - m["x0"], m["z1"] - m["z0"]) > 0.5}
        fixed = []
        for sh in shots:
            k_, _, a_ = sh.partition(":")
            if k_ in ("medium", "close", "extreme", "full", "low") and a_ in movers:
                sh = f"track:{a_}"
            fixed.append(sh)
        shots = fixed
        segs = []
        for j, s in enumerate(shots):
            a = tl["start"] + tl["dur"] * j / len(shots)
            e = tl["start"] + tl["dur"] * (j + 1) / len(shots)
            segs.append({"shot": s, "start": a, "end": e,
                         "move": beat.get("move") or ["push", "drift_l", "push", "orbit", "drift_r", "pull", "push", "rise"][
                             int(rng.integers(8))], "seed": int(rng.integers(1 << 30))})
        fx = beat.get("fx") or []
        fx = fx if isinstance(fx, list) else [fx]
        plans.append({"set": set_name, "b": b, "cast": cast, "extras": extras, "segs": segs, "fx": fx,
                      "time": beat.get("time"), "start": tl["start"], "end": tl["end"], "speaker": tl["speaker"],
                      "sfx": beat.get("sfx"), "music": beat.get("music"), "notes": notes, "dyn": dyn})
        prev_set, prev_cast = set_name, [dict(m, at=f"{m['x1']},{m['z1']},{m['yaw1']}", face=m.get("face"), y=m.get("y_end", m.get("y", 0.0)),
                                              keep_act=m.get("act") if m.get("act") in ("sit", "lie", "sleep", "dead", "kneel", "float", "fly") else None)
                                         for m in cast]
    return plans


def _alt_shot(shot, cast, rng):
    kind, _, arg = shot.partition(":")
    who = (arg.split(",")[0] if arg else None) or (cast[0]["who"] if cast else None)
    if not who:
        return "wide" if kind != "wide" else "crowd"
    if kind in ("close", "extreme"):
        return f"medium:{who}" if len(cast) < 2 else f"two:{cast[0]['who']},{cast[1]['who']}"
    if kind in ("wide", "crowd", "up", "top"):
        return f"medium:{who}"
    if kind in ("two", "over"):
        return f"close:{arg.split(',')[-1]}"
    return f"close:{who}"


# ----------------------------------------------------------------------------- per-frame state

def member_state(m, lt, dur):
    """Position and action of a cast member at local beat time lt."""
    act = m.get("act", "idle")
    x0, z0, x1, z1 = m["x0"], m["z0"], m["x1"], m["z1"]
    dist = math.hypot(x1 - x0, z1 - z0)
    yaw = m["yaw"]
    if dist > 0.05:
        speed = {"run": 12.0, "sneak": 3.0}.get(act, 6.0)
        if act not in ("walk", "run", "sneak", "fly", "float"):
            act = "walk"
        tmove = min(max(dur - 0.2, 0.3), dist / speed)
        u = min(1.0, lt / tmove)
        x, z = x0 + (x1 - x0) * u, z0 + (z1 - z0) * u
        if u < 1.0:
            yaw = math.atan2(x1 - x0, z1 - z0)
        else:
            act = m.get("then", "idle")
            yaw = m["yaw1"] if "yaw" not in m else float(m["yaw"])
            k = min(1.0, (lt - tmove) / 0.3)
            yaw = math.atan2(x1 - x0, z1 - z0) * (1 - k) + yaw * k
    else:
        x, z = x0, z0
    return x, z, yaw, act


def head_pos(m, st):
    size = float(m.get("size", st.get("size", 1.0)))
    return size


def scene_at(plan, t, stage, cast_pos_cache):
    """Return (items, char_positions) for absolute time t inside this plan."""
    lt = t - plan["start"]
    dur = plan["end"] - plan["start"]
    rend = stage.rend
    items = []
    b = plan["b"]
    for f in b.anim:
        f(items, t)
    items.extend(plan.get("dyn", ()))
    pos = {}
    for m in plan["cast"]:
        st = dict(stage.cast.get(m["who"], {}))
        if m.get("size"):
            st["size"] = float(m["size"])
        st = normalize_style(st)
        x, z, yaw, act = member_state(m, lt, dur)
        if m.get("look"):
            tgt = next((o for o in plan["cast"] if o["who"] == m["look"]), None)
            if tgt is not None and act not in ("walk", "run", "sneak"):
                tx, tz, _, _ = member_state(tgt, lt, dur)
                yaw = math.atan2(tx - x, tz - z)
        y = float(m.get("y", 0))
        ys = m.get("yprof")
        if ys:
            d = math.hypot(m["x1"] - m["x0"], m["z1"] - m["z0"])
            fi = min(1.0, math.hypot(x - m["x0"], z - m["z0"]) / max(d, 1e-6)) * (len(ys) - 1)
            i = min(int(fi), len(ys) - 2)
            y = ys[i] + (ys[i + 1] - ys[i]) * (fi - i)
        phase = (seed_of(m["who"]) % 100) / 17.0
        blink = ((t + phase) % 3.7) < 0.12
        mouth = False
        if plan["speaker"] == m["who"]:
            mouth = (int(t * 9) % 2 == 0) and lt < dur - 0.15
        face = m.get("face", "neutral")
        if face == "talk":
            face, mouth = "neutral", int(t * 9) % 2 == 0
        hold = m.get("hold")
        character(items, rend, st, x, z, yaw, act, lt, face, blink, mouth, phase=phase, y=y, hold=hold)
        size = float(st.get("size", 1.0))
        pos[m["who"]] = (x, y, z, yaw, size, act)
    for e in plan["extras"]:
        blink = ((t + e["phase"]) % 4.1) < 0.12
        character(items, rend, e["style"], e["x"], e["z"], e["yaw"], e["act"], t, e["face"], blink, False, phase=e["phase"],
                  y=e.get("y", 0.0))
    return items, pos


# ----------------------------------------------------------------------------- cameras

def ease(u):
    return u * u * (3 - 2 * u)


def camera_for(seg, t, pos, b, plan_cast, extras=()):
    kind, _, arg = seg["shot"].partition(":")
    names = [a for a in arg.split(",") if a] if arg else []
    rng = np.random.default_rng(seg["seed"])
    u = ease(min(1.0, max(0.0, (t - seg["start"]) / max(0.01, seg["end"] - seg["start"]))))
    side = 1 if rng.random() < 0.5 else -1

    def P(who):
        if who in pos:
            x, y, z, yaw, size, act = pos[who]
            lying = act in ("lie", "sleep", "dead", "fall")
            return np.array([x, y, z]), yaw, size, lying
        if who in b.spots:
            x, z, yaw = b.spots[who]
            return np.array([x, 0.0, z]), yaw, 1.0, False
        if who and "," in who:
            v = [float(c) for c in who.split(",")]
            return np.array([v[0], v[1] if len(v) > 2 else 0.0, v[-1]]), 0.0, 1.0, False
        c = b.spots["center"]
        return np.array([c[0], 0.0, c[1]]), 0.0, 1.0, False

    def fwd(yaw):
        return np.array([math.sin(yaw), 0.0, math.cos(yaw)])

    def right(yaw):
        return np.array([math.cos(yaw), 0.0, -math.sin(yaw)])

    up = np.array([0.0, 1.0, 0.0])
    fov = 52.0
    main = names[0] if names else (plan_cast[0]["who"] if plan_cast else None)
    p, yaw, size, lying = P(main)
    low = 1.0 * size if main in pos and pos[main][5] in ("sit", "kneel") else 0.0
    head = p + up * ((4.6 * size - low) if not lying else 0.9)
    chest = p + up * ((3.2 * size - low) if not lying else 0.8)
    # face the camera toward the character's front, a little off-axis
    off = 0.32 * side
    if kind == "close":
        d = 6.2 * size
        eye = head + fwd(yaw + off) * d + up * 0.1 * size
        tgt = head - up * 0.9 * size
        fov = 46
    elif kind == "extreme":
        d = 4.3 * size
        eye = head + fwd(yaw + off * 0.4) * d + up * 0.05
        tgt = head - up * 0.45 * size
        fov = 42
    elif kind == "medium":
        d = 7.0 * size
        eye = chest + fwd(yaw + off) * d + up * 0.9 * size
        tgt = chest + up * 0.4 * size
    elif kind == "full":
        d = 11.5 * size
        eye = p + up * 4.0 * size + fwd(yaw + off) * d
        tgt = p + up * 2.7 * size
    elif kind == "low":
        d = 6.5 * size
        eye = p + up * 0.9 + fwd(yaw + off) * d
        tgt = head + up * 0.6 * size
        fov = 56
    elif kind == "high":
        d = 8.0 * size
        eye = p + up * 11.0 * size + fwd(yaw + off) * d
        tgt = p + up * 2.0
    elif kind in ("two", "over"):
        a = P(names[0])[0] if names else p
        bb = P(names[1])[0] if len(names) > 1 else a + np.array([3.0, 0, 0])
        mid = (a + bb) / 2
        sep = np.linalg.norm((bb - a)[[0, 2]]) + 1e-6
        axis = (bb - a) / sep
        perp = np.array([-axis[2], 0, axis[0]])
        if perp[2] < 0:
            perp = -perp
        if kind == "two":
            # a vertical frame is narrow: look from a 3/4 angle so the pair overlaps in depth
            view = perp + axis * (0.9 if sep > 4 else 0.3) * side
            view /= np.linalg.norm(view) + 1e-9
            across = abs(float(np.dot(np.cross(view, up), axis))) * sep
            d = max(9.0, (across / 2 + 2.4) / 0.27)
            eye = mid + view * d + up * (3.2 + d * 0.08)
            tgt = mid + up * 3.2
        else:
            yb = math.atan2(*(bb - a)[[0, 2]])
            eye = a + up * 5.1 - axis * 3.0 + right(yb) * 1.5 * side
            tgt = bb + up * 4.2
    elif kind == "pov":
        eye = head + up * 0.1 + fwd(yaw) * 0.6
        tgt = head + fwd(yaw) * 10 - up * 0.8
        fov = 60
    elif kind == "back":
        eye = p + up * 6.2 * size - fwd(yaw) * 9.5 * size + right(yaw) * 1.3 * side
        tgt = p + up * 2.6 * size + fwd(yaw) * 3.5 * size
    elif kind == "track":
        eye = chest + (right(yaw) * 8.0 * side + up * 1.0 + fwd(yaw) * 2.0) * max(1.0, size)
        tgt = chest + fwd(yaw) * 1.5 * max(1.0, size)
    elif kind == "orbit":
        a0 = yaw + 0.9 * side * (u - 0.5)
        eye = chest + fwd(a0) * 9.0 * size + up * 2.2
        tgt = chest + up * 0.4
    elif kind == "up":
        c = np.array([b.spots["center"][0], 0, b.spots["center"][1]]) if not names else p
        eye = c + np.array([2.0, 1.6, 9.0])
        tgt = c + np.array([0.0, (60.0 if b.light_name and getattr(b, "tall", False) else 24.0), -40.0])
        fov = 64
    elif kind == "top":
        c = p if names else np.array([b.spots["center"][0], 0, b.spots["center"][1]])
        eye = c + up * 26 + np.array([0, 0, 6.0])
        tgt = c
        fov = 55
    elif kind == "at":
        # at:<spot>[,height]  or  at:<x>,<z>[,height]
        def num(v):
            try:
                float(v)
                return True
            except ValueError:
                return False
        if names and num(names[0]) and len(names) >= 2:
            hgt = float(names[2]) if len(names) > 2 else 4.0
            tgt = np.array([float(names[0]), hgt, float(names[1])])
        elif names:
            hgt = float(names[1]) if len(names) > 1 and num(names[1]) else 4.0
            tgt = P(names[0])[0] + up * hgt
        else:
            tgt = head
        eye = tgt + np.array([1.2 * side, 0.6, 9.0])
    elif kind == "crowd":
        if extras:
            pts = np.array([[e["x"], e.get("y", 0.0), e["z"]] for e in extras])
            med = np.median(pts, axis=0)
            near = pts[np.argsort(np.hypot(pts[:, 0] - med[0], pts[:, 2] - med[2]))[:max(4, int(len(pts) * 0.65))]]
            c = near.mean(axis=0)  # frame the main group, not stragglers at the edges
            fy = float(np.mean([e["yaw"] for e in extras]))
            spread = float(np.ptp(near[:, 0])) + 4
            d = min(26.0, max(14.0, spread * 1.1))
            eye = c + fwd(fy) * d + up * (6.0 + d * 0.15) + right(fy) * 3.0 * side
            tgt = c + up * 2.5
        else:
            c = np.array([b.spots["back"][0], 0, b.spots["back"][1]])
            eye = c + np.array([4.0 * side, 9.0, 16.0])
            tgt = c + np.array([0, 2.5, -4.0])
    else:  # wide
        c = np.array([b.spots["center"][0], 0, b.spots["center"][1]])
        if plan_cast:
            pts = np.array([P(m["who"])[0] for m in plan_cast])
            c = pts.mean(axis=0)
        eye = c + np.array([6.0 * side, 11.0, 24.0])
        tgt = c + np.array([0, 3.0, -6.0])
        fov = 54
    eye, tgt = np.asarray(eye, "f8"), np.asarray(tgt, "f8")
    # motion over the shot
    v = eye - tgt
    mv = seg["move"]
    if mv == "push":
        eye = tgt + v * (1.0 - 0.11 * u)
    elif mv == "pull":
        eye = tgt + v * (0.9 + 0.14 * u)
    elif mv in ("drift_l", "drift_r"):
        s = -1 if mv == "drift_l" else 1
        rv = np.cross(v, up)
        rv /= np.linalg.norm(rv) + 1e-9
        eye = eye + rv * s * (u - 0.5) * 1.4
        tgt = tgt + rv * s * (u - 0.5) * 0.6
    elif mv == "orbit" and kind not in ("pov", "up", "top"):
        a = 0.22 * (u - 0.5) * side
        c, s_ = math.cos(a), math.sin(a)
        eye = tgt + np.array([v[0] * c + v[2] * s_, v[1], -v[0] * s_ + v[2] * c])
    elif mv == "rise":
        eye = eye + up * (u - 0.5) * 1.2
    # keep the camera inside the set
    x0, x1, y0, y1, z0, z1 = b.bounds
    dof = {"close": 1.3, "extreme": 1.5, "medium": 0.9, "low": 0.8, "high": 0.7, "two": 0.6, "over": 0.9, "full": 0.5,
           "back": 0.7, "track": 0.6, "orbit": 0.8, "pov": 0.4, "at": 0.9}.get(kind, 0.45)
    clamp = lambda e: np.array([min(max(e[0], x0), x1), min(max(e[1], y0), y1), min(max(e[2], z0), z1)])  # noqa: E731
    subjects = set(names[:1]) if kind == "over" else set(names) | ({main} if main else set())
    if kind == "over" and len(names) > 1:
        subjects = {names[1]}
    others = [(v[0], v[1], v[2], v[4]) for w, v in pos.items() if w not in subjects and not (kind == "over" and w == names[0])]
    if kind != "crowd":
        others += [(e["x"], e.get("y", 0.0), e["z"], float(e["style"].get("size", 1.0))) for e in extras]
    want = np.linalg.norm(eye - tgt)

    def swing(e, ang):
        v0 = e - tgt
        c, s_ = math.cos(ang), math.sin(ang)
        return tgt + np.array([v0[0] * c + v0[2] * s_, v0[1], -v0[0] * s_ + v0[2] * c])

    if "turn" not in seg:  # once per shot: swing around the subject (and come closer) until the view is clear
        seg["turn"], seg["near"] = 0.0, 1.0
        if kind not in ("pov", "up", "top"):
            done = False
            for near in (1.0, 0.8, 0.65):
                for ang in (0.0, 0.5, -0.5, 1.0, -1.0, 1.6, -1.6, 2.4, -2.4):
                    cand = clamp(tgt + (swing(eye, ang) - tgt) * near)
                    if np.linalg.norm(cand - tgt) > 0.6 * want and not clear_fraction(b, cand, tgt, others):
                        seg["turn"], seg["near"], done = ang, near, True
                        break
                if done:
                    break
    if seg["turn"]:
        eye = swing(eye, seg["turn"])
    if seg.get("near", 1.0) != 1.0:
        eye = tgt + (eye - tgt) * seg["near"]
    eye = clamp(eye)
    if kind not in ("pov", "up", "top") and np.linalg.norm(eye - tgt) < 0.55 * want:
        # a wall or the set edge is too close (often a character walking toward us): look from elsewhere
        best, bd = eye, np.linalg.norm(eye - tgt)
        for ang in (0.8, -0.8, 1.6, -1.6, 2.4, -2.4, 3.14):
            cand = clamp(swing(eye, ang))
            d = np.linalg.norm(cand - tgt)
            if d > bd + 0.3:
                best, bd = cand, d
        eye = best
    eye = unblock(b, eye, tgt, others)
    return {"eye": eye, "target": tgt, "fov": fov, "dof": dof}


def clear_fraction(b, eye, tgt, others=()):
    """0 when the line of sight is clear, else how far along it the last obstacle is."""
    inv = colliders(b)
    fr = np.linspace(0.0, 0.88, 14)
    pts = eye[None, :] + (tgt - eye)[None, :] * fr[:, None]
    hit = blocked(inv, pts)
    for (x, y, z, size) in others:
        hit |= (np.hypot(pts[:, 0] - x, pts[:, 2] - z) < 1.35 * size) & (pts[:, 1] > y - 0.2) & (pts[:, 1] < y + 5.9 * size)
    return float(fr[np.where(hit)[0].max()] + 0.08) if hit.any() else 0.0


def colliders(b):
    """Inverse transforms of the set's solid parts (cached on the builder)."""
    if getattr(b, "_inv", None) is None:
        Ms = []
        for mesh, M, *_ in b.items:
            sc = np.linalg.norm(M[:3, :3], axis=0)
            if sc.min() < 0.12 or sc.max() > 200:  # decals and the endless ground
                continue
            Ms.append(M)
        b._inv = np.linalg.inv(np.array(Ms, "f8")) if Ms else np.zeros((0, 4, 4))
    return b._inv


def blocked(inv, pts):
    if not len(inv):
        return np.zeros(len(pts), bool)
    P = np.c_[pts, np.ones(len(pts))]
    loc = np.einsum("nij,kj->nki", inv, P)[..., :3]
    inside = np.all(np.abs(loc) <= 0.52, axis=2)
    return inside.any(axis=0)


def unblock(b, eye, tgt, others=()):
    f = clear_fraction(b, eye, tgt, others)
    if not f:
        return eye
    d = np.linalg.norm(tgt - eye)
    keep = max(0.0, 1 - 3.2 / max(d, 1e-6))  # never closer than ~3 units: that would be inside the subject
    return eye + (tgt - eye) * min(f, keep)


# ----------------------------------------------------------------------------- effects

def apply_fx(plan, t, cam, light, items, rng_seed):
    lt = t - plan["start"]
    dur = plan["end"] - plan["start"]
    fx = plan["fx"]
    tgt = np.asarray(cam["target"])
    if "shake" in fx:
        k = max(0.0, 1 - lt / 0.9) * 0.28 + 0.04
        cam["eye"] = cam["eye"] + np.array([math.sin(t * 73) * k, math.sin(t * 61) * k, math.cos(t * 67) * k])
        cam["target"] = tgt + np.array([math.sin(t * 59) * k * 0.6, math.cos(t * 71) * k * 0.6, 0])
    if "zoom" in fx:
        cam["fov"] = cam["fov"] * (1 - 0.22 * min(1.0, lt / 0.18))
    if "flash" in fx:
        light["fade"] = max(light.get("fade", 0), max(0.0, 1 - lt / 0.35))
        light["fade_col"] = (1, 1, 1)
    if "fade_in" in fx:
        light["fade"] = max(light.get("fade", 0), max(0.0, 1 - lt / 0.5))
        light["fade_col"] = (0, 0, 0)
    if "fade_out" in fx:
        light["fade"] = max(light.get("fade", 0), max(0.0, (lt - (dur - 0.6)) / 0.6))
        light["fade_col"] = (0, 0, 0)
    if "dark" in fx:
        light["grade"] = tuple(g * 0.62 for g in light.get("grade", (1, 1, 1)))
    if "red" in fx:
        pulse = 0.5 + 0.5 * math.sin(t * 7)
        light["points"] = list(light.get("points", [])) + [
            {"pos": tuple(tgt + np.array([0, 6, 3])), "col": (1.0, 0.1, 0.08), "power": 1.0 + 1.6 * pulse, "radius": 30}]
        g = light.get("grade", (1, 1, 1))
        light["grade"] = (g[0] * 1.1, g[1] * (0.75 + 0.1 * pulse), g[2] * (0.75 + 0.1 * pulse))
    if "glow" in fx:
        light["points"] = list(light.get("points", [])) + [
            {"pos": tuple(tgt + np.array([0, 2, 4])), "col": (0.7, 0.85, 1.0), "power": 1.6, "radius": 18}]
    parts = {"rain": 220, "snow": 160, "confetti": 120, "sparkle": 60, "money": 70, "hearts": 40, "smoke": 26, "dust": 40,
             "stuff": 28}
    for name, cnt in parts.items():
        if name not in fx:
            continue
        r = np.random.default_rng(rng_seed + seed_of(name))
        base = r.uniform(-1, 1, (cnt, 3)) * np.array([10, 1, 10])
        speed = r.uniform(0.6, 1.4, cnt)
        for k in range(cnt):
            bx, _, bz = base[k]
            if name == "rain":
                y = 18 - ((t * 26 * speed[k] + k * 3.1) % 20)
                items.append(("box", bw.T(tgt[0] + bx, y, tgt[2] + bz) @ bw.S(0.05, 0.9, 0.05), (0.7, 0.8, 0.95), 0.3, 0.5, -1, 0))
            elif name == "snow":
                y = 16 - ((t * 2.5 * speed[k] + k * 1.7) % 18)
                items.append(("box", bw.T(tgt[0] + bx + math.sin(t + k) * 0.6, y, tgt[2] + bz) @ bw.S(0.16), (1, 1, 1), 0.8, 0, -1, 0))
            elif name in ("confetti", "money", "hearts"):
                y = 16 - ((t * 5 * speed[k] + k * 2.3) % 18)
                col = {"confetti": [(1, .2, .3), (.2, .6, 1), (1, .85, .2), (.3, .9, .4), (.9, .3, .9)][k % 5],
                       "money": (0.3, 0.72, 0.36), "hearts": (1.0, 0.25, 0.45)}[name]
                sz = {"confetti": (0.35, 0.05, 0.22), "money": (0.9, 0.05, 0.45), "hearts": (0.45, 0.45, 0.12)}[name]
                items.append(("box", bw.T(tgt[0] + bx, y, tgt[2] + bz) @ bw.RY(t * 3 + k) @ bw.RX(t * 4 + k) @ bw.S(*sz),
                              col, 0.35, 0.3, -1, 0))
            elif name == "sparkle":
                y = 1 + ((k * 1.3) % 7) + math.sin(t * 2 + k) * 0.4
                s = 0.12 + 0.1 * abs(math.sin(t * 5 + k))
                items.append(("box", bw.T(tgt[0] + bx * 0.6, y, tgt[2] + bz * 0.5) @ bw.RY(t + k) @ bw.S(s), (1, 0.95, 0.6), 1.0, 0, -1, 0))
            elif name in ("smoke", "dust"):
                y = ((t * (0.9 if name == "smoke" else 0.4) * speed[k] + k * 0.7) % (5 if name == "smoke" else 2.0))
                sz = (0.45 - y * 0.06) if name == "smoke" else 0.12
                c = (0.62, 0.62, 0.66) if name == "smoke" else (0.85, 0.78, 0.62)
                items.append(("box", bw.T(tgt[0] + bx * 0.8, y + 0.2, tgt[2] + bz * 0.5) @ bw.RY(t + k) @ bw.RX(t * 0.7 + k) @ bw.S(max(0.08, sz)),
                              c, 0.15, 0, -1, 0))
            elif name == "stuff":
                y = 16 - ((t * 7 * speed[k] + k * 2.9) % 18)
                col = [(0.85, 0.3, 0.3), (0.3, 0.55, 0.9), (0.95, 0.85, 0.4), (0.55, 0.38, 0.24), (0.9, 0.9, 0.92)][k % 5]
                sz = [(1.2, 0.5, 0.9), (0.9, 1.2, 0.9), (1.4, 0.35, 1.0)][k % 3]
                items.append(("rbox", bw.T(tgt[0] + bx, y, tgt[2] + bz) @ bw.RY(t * 2 + k) @ bw.RX(t * 3 + k) @ bw.S(*sz),
                              col, 0.0, 0.3, -1, 0))


# ----------------------------------------------------------------------------- captions

def ass_time(t):
    t = max(0.0, t)
    h = int(t // 3600)
    m = int(t % 3600 // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def write_ass(path, timeline, total, headline=None, part=None, caption_y=None):
    cfg = load_cfg()
    y = int(caption_y if caption_y is not None else cfg.get("caption_y", 1110))
    fs = int(cfg.get("caption_size", 140))
    lines = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {OUT_W}", f"PlayResY: {OUT_H}", "WrapStyle: 2", "",
             "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
             "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
             "MarginR, MarginV, Encoding",
             f"Style: W,{CAPTION_FONT},{fs},&H0034DFFF,&H0034DFFF,&H001A1A1A,&H78000000,0,0,0,0,100,100,0,0,1,10,6,5,40,40,0,1",
             f"Style: H,{CAPTION_FONT},84,&H00FFFFFF,&H00FFFFFF,&H00101010,&H96000000,0,0,0,0,100,100,0,0,1,9,5,8,60,60,235,1",
             f"Style: P,{CAPTION_FONT},54,&H00101010,&H00101010,&H0034DFFF,&H0034DFFF,0,0,0,0,100,100,1,0,3,14,0,8,70,70,0,1",
             "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    if headline:  # the hook, pinned at the top for the whole video (wraps to two lines)
        lines.append(f"Dialogue: 1,{ass_time(0)},{ass_time(total + 1)},H,,0,0,0,,{{\\q0}}{headline.upper()}")
    if part:
        lines.append(f"Dialogue: 1,{ass_time(0)},{ass_time(total + 1)},P,,0,0,0,,{{\\pos(540,{520 if headline else 250})}}"
                     f" PART {part} ")
    words = []
    for b in timeline:
        for w in b["words"]:
            parts = [p for p in w["w"].split("-") if p] if w["w"].count("-") >= 1 and len(w["w"]) > 9 else [w["w"]]
            if len(parts) == 1:
                words.append(w)
                continue
            emph = "*" in w["w"]
            n = sum(len(p) for p in parts)
            t, span = w["s"], max(0.05, w["e"] - w["s"])
            for p in parts:  # long hyphenated words show one piece at a time
                d = span * len(p) / n
                words.append({"w": (f"*{p.strip('*')}*" if emph else p), "s": t, "e": t + d})
                t += d
    for i, w in enumerate(words):
        nxt = words[i + 1]["s"] if i + 1 < len(words) else w["e"] + 0.5
        end = min(nxt, max(w["e"] + 0.35, w["s"] + 0.18))
        if i + 1 < len(words):
            end = min(end, nxt)
        raw = w["w"]
        emph = "*" in raw or (raw.strip(".,!?;:'\"").isupper() and len(raw.strip(".,!?;:'\"")) > 1)
        txt = raw.replace("*", "").strip()
        if not txt:
            continue
        core = re.sub(r"^[\"“‘(]+|[\"”’)]+$", "", txt)
        core = core.rstrip(",;:")
        n = len(core.rstrip(".!?…"))
        size = fs if n <= 8 else int(fs * 8.6 / n)
        col = r"{\c&H00FFFFFF&}" if emph else ""
        pop = r"{\fscx78\fscy78\t(0,80,\fscx104\fscy104)\t(80,140,\fscx100\fscy100)}"
        lines.append(f"Dialogue: 0,{ass_time(w['s'])},{ass_time(end)},W,,0,0,0,,{{\\pos(540,{y})\\fs{size}}}{pop}{col}{core}")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


# ----------------------------------------------------------------------------- audio mix

def mix_audio(story, voiced, timeline, plans, total, seed):
    n = int(total * SR) + SR
    voice = np.zeros(n, np.float32)
    for v, tl in zip(voiced, timeline):
        s0 = int(tl["start"] * SR)
        a = v["audio"]
        e = min(len(a), n - s0)
        voice[s0:s0 + e] += a[:e]
    voice = voice_chain(voice)
    # energy curve: rises toward the climax, follows beat "music" marks
    secs = (int(total) + 2) * INTEN_RES
    inten = np.full(secs, 0.75, np.float32)
    climax = story.get("climax_at")
    for k in range(secs):
        frac = k / INTEN_RES / max(1, total)
        inten[k] = 0.65 + 0.45 * frac ** 1.6
    for p in plans:
        m = p.get("music")
        if not m:
            continue
        a, b = int(p["start"] * INTEN_RES), int(math.ceil(p["end"] * INTEN_RES))
        if m == "stop":
            inten[a:b] = 0.0
        elif m == "up":
            inten[a:b] = np.maximum(inten[a:b], 1.25)
        elif m == "down":
            inten[a:b] *= 0.5
    if load_cfg().get("huss_music_off"):  # nothing under the huss: the music stays silent through the chant
        for v, tl in zip(voiced, timeline):
            if v.get("chant"):
                inten[int(tl["start"] * INTEN_RES):int(math.ceil(tl["end"] * INTEN_RES))] = 0.0
    if climax:
        pass
    mus = music(story.get("mood", "mystery"), total + 1, seed, inten)[:n]
    if len(mus) < n:
        mus = np.pad(mus, (0, n - len(mus)))
    # duck under the voice
    win = int(0.05 * SR)
    env = np.sqrt(np.convolve(voice ** 2, np.ones(win) / win, mode="same"))
    env = env / (env.max() or 1)
    env = np.convolve(env, np.ones(int(0.25 * SR)) / int(0.25 * SR), mode="same")
    mus = mus * (1 - 0.72 * np.clip(env * 2.2, 0, 1)) * float(load_cfg().get("music_gain", 0.32))
    # huss chant: the beat pumps out of the way of every huss (sidechain), so the clap never masks the hiss
    pump = np.ones(n, np.float32)
    for v, tl in zip(voiced, timeline):
        if not v.get("chant"):
            continue
        for w in tl["words"]:
            a0, a1 = int((w["s"] - 0.02) * SR), int((w["e"] + 0.04) * SR)
            if a0 < 0 or a1 >= n:
                continue
            dip = np.full(a1 - a0, float(load_cfg().get("huss_duck", 0.3)), np.float32)
            r = min(len(dip), int(0.12 * SR))
            dip[-r:] = np.linspace(dip[0], 1.0, r)  # release back into the groove
            pump[a0:a1] = np.minimum(pump[a0:a1], dip)
    mus = mus * pump
    fxbus = np.zeros(n, np.float32)
    rng = np.random.default_rng(seed)
    cut_times = sorted({round(s["start"], 3) for p in plans for s in p["segs"]})
    for ct in cut_times[1:]:
        w = sfx("whoosh", rng) * 0.22
        s0 = max(0, int((ct - 0.18) * SR))
        e = min(len(w), n - s0)
        fxbus[s0:s0 + e] += w[:e]
    for p in plans:
        names = p.get("sfx") or []
        names = names if isinstance(names, list) else [names]
        for nm in names:
            at = 0.0
            if isinstance(nm, dict):
                at, nm = float(nm.get("at", 0)), nm.get("name", "pop")
            elif "@" in str(nm):
                nm, _, a = str(nm).partition("@")
                at = float(a)
            w = sfx(nm, rng)
            s0 = int((p["start"] + at) * SR)
            e = min(len(w), n - s0)
            if e > 0:
                fxbus[s0:s0 + e] += w[:e] * 0.8
    mix = voice + mus + fxbus * float(load_cfg().get("sfx_gain", 0.5))
    mix = np.tanh(mix * 1.1) / math.tanh(1.1)
    return mix.astype(np.float32)


def loudness(path):
    """Integrated loudness (LUFS) of a wav, measured by ffmpeg's EBU R128 meter."""
    ff = "/usr/local/bin/ffmpeg" if Path("/usr/local/bin/ffmpeg").exists() else __import__("imageio_ffmpeg").get_ffmpeg_exe()
    r = subprocess.run([ff, "-hide_banner", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    vals = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return float(vals[-1]) if vals else None


def write_loud_wav(path, x, target=-13.0):
    """Write the mix at a set loudness: measure, apply the gain, soft-limit the peaks."""
    write_wav(path, x)
    lu = loudness(path)
    if lu is not None:
        g = 10 ** ((target - lu) / 20)
        y = x * g
        y = np.where(np.abs(y) > 0.9, np.sign(y) * (0.9 + 0.08 * np.tanh((np.abs(y) - 0.9) / 0.08)), y)
        write_wav(path, y.astype(np.float32))


def write_wav(path, x, sr=SR):
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# ----------------------------------------------------------------------------- render

def light_for(plan, stage):
    b = plan["b"]
    name = plan.get("time") or b.light_name
    if plan.get("time") == "night" and b.light_name.startswith("indoor"):
        name = "indoor_dark"
    L = vivid(bw.lighting(name), name)
    L["points"] = list(b.points)
    return L


LIGHT_DEFAULTS = {"sat": 1.05, "bloom": 0.9, "dof": 1.0, "contrast": 0.35, "vignette": 0.35, "fill": 0.0}


def vivid(L, name):
    """The block-story colour look (config block_story.vivid; Dec 19, 2026, the user: rich, saturated colours
    hold viewers, washed-out ones don't): the preset's own overrides first, then the shared grade, where a
    key ending in _mul scales the preset's value."""
    v = load_cfg().get("vivid") or {}
    if not v or v.get("off"):
        return L
    own = {k: x for k, x in (v.get(name) or {}).items() if not k.startswith("_")}
    L.update(own)
    for k, x in (v.get("all") or {}).items():
        if k.startswith("_"):
            continue
        if k.endswith("_mul"):
            base = k[:-4]
            L[base] = float(L.get(base, LIGHT_DEFAULTS.get(base, 1.0))) * float(x)
        elif k not in own:
            L[k] = x
    return L


def prewarm(story, stage):
    faces = {"neutral"} | set()
    for beat in story["beats"]:
        for e in (beat.get("cast") or []):
            m = parse_member(e)
            if m.get("face"):
                faces.add(m["face"])
    for f in faces:
        for bl in (False, True):
            for mo in (False, True):
                face_layer(stage.rend, f, bl, mo)
    for beat in story["beats"]:
        stage.set(beat.get("set") or list(story.get("sets", {"void": {}}).keys())[0])


def render_one(stage, plans, pi, seg, t):
    plan = plans[pi]
    items, pos = scene_at(plan, t, stage, None)
    cam = camera_for(seg, t, pos, plan["b"], plan["cast"], plan["extras"])
    light = light_for(plan, stage)
    if light.get("fill", 0) > 0:  # soft light from the camera so faces read in dark scenes
        e = np.asarray(cam["eye"])
        light["points"] = list(light.get("points", []))[:3] + [
            {"pos": tuple(e + np.array([0.0, 1.0, 0.0])), "col": (0.85, 0.88, 1.0), "power": light["fill"], "radius": 26}]
    apply_fx(plan, t, cam, light, items, stage.seed + pi)
    if t < 0.3 and pi == 0:
        light["fade"] = max(light.get("fade", 0), 1 - t / 0.3)
    return stage.rend.render(items, cam, light, static=[stage.static[plan["set"]]])


def frames(story, plans, stage, total, fps, only=None):
    """Yield (t, raw_rgb_bytes)."""
    times = only if only is not None else [k / fps for k in range(int(total * fps))]
    pi = 0
    for t in times:
        while pi + 1 < len(plans) and t >= plans[pi + 1]["start"]:
            pi += 1
        if only is not None:
            pi = max(i for i, p in enumerate(plans) if p["start"] <= t or i == 0)
        plan = plans[pi]
        seg = next((s for s in plan["segs"] if s["start"] <= t < s["end"]), plan["segs"][-1])
        yield t, render_one(stage, plans, pi, seg, t)


def detail(buf, w, h):
    """How much is going on in a frame: near 0 for a wall or the inside of something."""
    a = np.frombuffer(buf, np.uint8).reshape(h, w, 3).astype(np.float32).mean(axis=2)
    a = a[:h - h % 20, :w - w % 20].reshape(h // 20, 20, w // 20, 20).mean(axis=(1, 3))
    g = float(np.abs(np.diff(a, axis=0)).mean() + np.abs(np.diff(a, axis=1)).mean())
    # judged relative to brightness, so a dark scene with glowing eyes still counts as detailed
    return g / (float(a.mean()) + 8.0) * 40.0, float(a.std())


def fix_blank_shots(plans, stage, log=print):
    """Sample every shot; replace any that shows a blank wall or the inside of an object."""
    rw, rh = stage.rend.W, stage.rend.H
    fixed = 0
    for pi, plan in enumerate(plans):
        for seg in plan["segs"]:
            def score(shot):
                trial = dict(seg, shot=shot)
                trial.pop("turn", None)
                worst = 99.0
                for f in (0.08, 0.5, 0.92):
                    t = seg["start"] + (seg["end"] - seg["start"]) * f
                    if any(x in plan["fx"] for x in ("flash", "fade_in")):  # skip the white/black flash itself
                        t = max(t, plan["start"] + 0.5)
                    if "fade_out" in plan["fx"]:
                        t = min(t, plan["end"] - 0.7)
                    g, sd = detail(render_one(stage, plans, pi, trial, t), rw, rh)
                    worst = min(worst, g if sd > 4 else g * 0.3)
                return worst, trial.get("turn")
            sc, _ = score(seg["shot"])
            if sc >= 3.5:
                continue
            names = [m["who"] for m in plan["cast"]]
            main = names[0] if names else None
            cands = []
            if main:
                cands += [f"medium:{main}", f"full:{main}", f"close:{main}", f"low:{main}"]
            if len(names) > 1:
                cands.append(f"two:{names[0]},{names[1]}")
            if plan["extras"]:
                cands.append("crowd")
            cands += ["wide", "top"]
            best, bs = seg["shot"], sc
            for c in cands:
                if c == seg["shot"]:
                    continue
                cs, _ = score(c)
                if cs > bs:
                    best, bs = c, cs
                if cs >= 3.5:
                    break
            log(f"  shot fix: beat {pi + 1} {seg['shot']} ({sc:.1f}) -> {best} ({bs:.1f})")
            seg["shot"] = best
            seg.pop("turn", None)
            fixed += 1
    return fixed


def load_story(path):
    story = json.loads(Path(path).read_text())
    story.setdefault("cast", {})
    story.setdefault("sets", {})
    return story


def check_story(story):
    """Return (errors, warnings, stats)."""
    errs, warns = [], []
    beats = story.get("beats") or []
    if not beats:
        errs.append("no beats")
    sets = story.get("sets", {})
    for k, v in sets.items():
        if v.get("prefab", k) not in PREFABS:
            errs.append(f"set {k}: unknown prefab {v.get('prefab', k)} (use one of {', '.join(SET_NAMES)})")
    words = 0
    cast = story.get("cast", {})
    for i, b in enumerate(beats):
        text = b.get("say") or b.get("line") or ""
        n = len(text.split())
        words += n
        if n > 34:
            warns.append(f"beat {i + 1}: {n} words (split it; keep beats under ~28 words)")
        s = b.get("set")
        if s and s not in sets and s not in PREFABS:
            errs.append(f"beat {i + 1}: set {s} is not defined in sets")
        for e in (b.get("cast") or []):
            m = parse_member(e)
            if not m["who"].startswith("crowd") and m["who"] not in cast:
                errs.append(f"beat {i + 1}: cast member {m['who']} is not in cast")
            if m.get("unknown"):
                warns.append(f"beat {i + 1}: {m['who']}: unknown words {m['unknown']} (not an act or face)")
            if m.get("act") and m["act"] not in ACTS:
                warns.append(f"beat {i + 1}: unknown act {m['act']}")
            if m.get("face") and m["face"] not in EXPRESSIONS:
                warns.append(f"beat {i + 1}: unknown face {m['face']}")
            if m.get("as") and m["as"] not in cast:
                errs.append(f"beat {i + 1}: crowd as:{m['as']} is not in cast")
        shots = b.get("shot")
        for sh in (shots if isinstance(shots, list) else [shots] if shots else []):
            k = sh.split(":")[0]
            if k not in SHOTS:
                errs.append(f"beat {i + 1}: unknown shot {sh}")
        for f in (b.get("fx") or []) if isinstance(b.get("fx"), list) else ([b["fx"]] if b.get("fx") else []):
            if f not in FX:
                warns.append(f"beat {i + 1}: unknown fx {f}")
        for f in (b.get("sfx") or []) if isinstance(b.get("sfx"), list) else ([b["sfx"]] if b.get("sfx") else []):
            if str(f).split("@")[0] not in SFX:
                warns.append(f"beat {i + 1}: unknown sfx {f}")
        if b.get("who") and b["who"] not in cast:
            errs.append(f"beat {i + 1}: speaker {b['who']} is not in cast")
    if story.get("mood") and story["mood"] not in MOODS:
        warns.append(f"mood {story['mood']} unknown (use {', '.join(MOODS)})")
    fmt = story.get("format", "short")
    ranges = load_cfg().get("formats", {})
    if fmt not in ranges:
        errs.append(f"format {fmt} unknown (use {', '.join(ranges) or 'short'})")
    lo, hi = ranges.get(fmt, load_cfg().get("words", [300, 560]))
    if fmt == "huss" and "huss" not in " ".join((b.get("say") or "").lower() for b in beats):
        warns.append("huss format: the narrator never says the huss breaths (\"Huss. Huss. Huss.\")")
    if fmt in ("short", "part") and not story.get("headline"):
        warns.append("no headline: add the hook rule as \"headline\" (pinned at the top of the video)")
    if fmt in ("huss", "short", "part") and beats:  # THE FIRST SECOND (the user's call, Dec 17, 2026)
        b1 = beats[0]
        t1 = b1.get("say") or ""
        n1 = len(t1.split())
        if not b1.get("say"):
            warns.append("first second: beat 1 must be the narrator's hook line (say), not a character's line")
        if fmt == "huss" and n1 > 12:
            warns.append(f"first second: beat 1 has {n1} words; the hook lands in 12 or fewer")
        if fmt != "huss" and n1 > 18:
            warns.append(f"first second: beat 1 has {n1} words; rule + price in 18 or fewer")
        if fmt != "huss" and not re.search(r"\b(if|when|never|every|everybody|nobody|only|don't|whoever)\b", t1, re.I):
            warns.append("first second: beat 1 should state the rule and its price (\"In this town, if you ..., ...\")")
        sh = b1.get("shot")
        first_shot = (sh[0] if isinstance(sh, list) else sh) or ""
        if first_shot.split(":")[0] in ("wide", "up", "top", "high", "crowd"):
            warns.append(f"first second: beat 1 opens on '{first_shot}'; open on a face or the threat (close, medium, low, two, track)")
        fx1 = b1.get("fx") or []
        if "dark" in (fx1 if isinstance(fx1, list) else [fx1]):
            warns.append("first second: no 'dark' fx on beat 1 (the first frame is the thumbnail)")
        if not b1.get("sfx"):
            warns.append("first second: put a sound on frame 1 (sfx boom/whoosh/zap/heartbeat @0)")
        ms = [parse_member(e) for e in (b1.get("cast") or [])]
        if not ms or all(m.get("act") in (None, "idle") and m.get("face") in (None, "blank", "neutral") for m in ms):
            warns.append("first second: someone must already be moving or reacting in beat 1 (an act, not idle)")
        if len(story.get("headline", "")) > 48:
            warns.append("first second: headline over ~45 characters; it must read in one second")
    if fmt in ("short", "part") and beats:  # THE QUESTION THAT KEEPS THEM WATCHING (the user's call, Dec 19, 2026)
        my = story.get("mystery") or {}
        part1 = fmt == "part" and story.get("part") == 1
        if not my.get("question"):
            warns.append('mystery: add "mystery": {"question": "<what the viewer must stay to find out>", "answer_beat": <n>}'
                         " (THE QUESTION THAT KEEPS THEM WATCHING in the prompt)")
        elif my.get("answer_beat") is None and not part1:
            warns.append("mystery: no answer_beat; only a Part 1 may leave its question open")
        elif my.get("answer_beat") is not None and int(my["answer_beat"]) < max(3, round(0.7 * len(beats))):
            warns.append(f"mystery: answered at beat {my['answer_beat']} of {len(beats)}; hold the answer to the last"
                         " ~30% of the beats")
    if words < lo:
        warns.append(f"only {words} words; aim for {lo}-{hi}")
    if words > hi:
        warns.append(f"{words} words; aim for {lo}-{hi}")
    if not story.get("title"):
        errs.append("missing title")
    return errs, warns, {"words": words, "beats": len(beats)}


def cmd_check(a):
    story = load_story(a.story)
    errs, warns, st = check_story(story)
    print(json.dumps({"ok": not errs, "errors": errs, "warnings": warns, **st}, indent=1))
    sys.exit(1 if errs else 0)


def prepare(story_path, res):
    story = load_story(story_path)
    _FORMAT["name"] = story.get("format")
    errs, warns, _ = check_story(story)
    if errs:
        sys.exit("story has errors:\n" + "\n".join(errs))
    seed = seed_of(story.get("title", "") + str(story.get("seed", "")))
    rw = int(res)
    rh = int(round(rw * 16 / 9 / 2) * 2)
    rend = bw.Renderer(rw, rh, samples=1, layers=int(load_cfg().get("tex_layers", 120)))
    stage = Stage(story, rend, seed)
    return story, stage, seed, warns


def cmd_stills(a):
    story, stage, seed, warns = prepare(a.story, a.res)
    narr, sm = get_voice_engine()
    voiced = voice_beats(story, narr, sm) if not a.no_voice else [
        {"audio": np.zeros(int(SR * max(1.5, len((b.get('say') or b.get('line') or '').split()) / 3.2)), np.float32),
         "words": [], "speaker": None} for b in story["beats"]]
    timeline, total = build_timeline(story, voiced)
    prewarm(story, stage)
    plans = plan_beats(story, stage, timeline)
    if not a.no_fix:
        fix_blank_shots(plans, stage)
    want = [int(x) - 1 for x in a.beats.split(",")] if a.beats else list(range(len(plans)))
    times, beat_of = [], []
    for i in want:
        if 0 <= i < len(plans):
            for s in plans[i]["segs"]:
                times.append(s["start"] + (s["end"] - s["start"]) * 0.6)
                beat_of.append(i + 1)
    import pygame
    out_dir = Path(a.out or (Path(os.environ.get("CLIPKIT_WORK", Path.home() / "rawcut-work")) / "block_stills"))
    out_dir.mkdir(parents=True, exist_ok=True)
    rw, rh = stage.rend.W, stage.rend.H
    paths = []
    for t, buf in frames(story, plans, stage, total, FPS, only=times):
        arr = np.frombuffer(buf, np.uint8).reshape(rh, rw, 3)[::-1]
        bn = beat_of[min(range(len(times)), key=lambda k: abs(times[k] - t))] if times else 0
        p = out_dir / f"b{bn:02d}_{t:06.2f}.png"
        pygame.image.save(pygame.image.frombuffer(arr.tobytes(), (rw, rh), "RGB"), str(p))
        paths.append(str(p))
    print(json.dumps({"stills": paths, "duration": round(total, 1), "warnings": warns,
                      "physics": [n for p in plans for n in p["notes"]]}, indent=1))


def cmd_physics(a):
    """Plan every beat without drawing it and list what the physics had to fix or couldn't."""
    story, stage, seed, warns = prepare(a.story, 240)
    voiced = [{"audio": np.zeros(int(SR * max(1.5, len((b.get('say') or b.get('line') or '').split()) / 3.2)), np.float32),
               "words": [], "speaker": None} for b in story["beats"]]
    timeline, total = build_timeline(story, voiced)
    plans = plan_beats(story, stage, timeline)
    notes = [n for p in plans for n in p["notes"]]
    must = [n for n in notes if any(k in n for k in ("stands in the lava", "nothing to stand on", "still overlaps",
                                                       "left out", "sits on the floor", "walks through"))]
    print(json.dumps({"ok": not must, "fix_in_json": must, "auto_fixed": [n for n in notes if n not in must]}, indent=1))


def cmd_make(a):
    t0 = time.time()
    story, stage, seed, warns = prepare(a.story, a.res)
    narr, sm = get_voice_engine()
    voiced = voice_beats(story, narr, sm)
    timeline, total = build_timeline(story, voiced)
    prewarm(story, stage)
    plans = plan_beats(story, stage, timeline)
    nfix = fix_blank_shots(plans, stage)
    work = Path(os.environ.get("CLIPKIT_WORK", Path.home() / "rawcut-work")) / "block_story"
    work.mkdir(parents=True, exist_ok=True)
    tag = slug(story["title"])
    wav = work / f"{tag}.wav"
    ass = work / f"{tag}.ass"
    write_loud_wav(wav, mix_audio(story, voiced, timeline, plans, total, seed), float(load_cfg().get("lufs", -13)))
    write_ass(ass, timeline, total, story.get("headline"), story.get("part"))
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = out_dir / f"{stamp}-{tag}.mp4"
    rw, rh = stage.rend.W, stage.rend.H
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe() if not Path("/usr/local/bin/ffmpeg").exists() else "/usr/local/bin/ffmpeg"
    fontsdir = FONT_DIR.as_posix().replace(":", r"\:")
    ass_arg = ass.as_posix().replace(":", r"\:")  # forward slashes: ffmpeg filters read "\" as an escape
    vf = (f"vflip,scale={OUT_W}:{OUT_H}:flags=lanczos,"
          f"subtitles='{ass_arg}':fontsdir='{fontsdir}'")
    cmd = [ff, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{rw}x{rh}", "-r", str(FPS), "-i", "-",
           "-i", str(wav), "-vf", vf, "-c:v", "libx264", "-preset", a.preset, "-crf", "23", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-af", "alimiter=limit=0.78:level=false", "-shortest",
           "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    nfr = int(total * FPS)
    last = time.time()
    for k, (t, buf) in enumerate(frames(story, plans, stage, total, FPS)):
        proc.stdin.write(buf)
        if time.time() - last > 30:
            last = time.time()
            print(f"  frame {k}/{nfr} ({(time.time() - t0) / 60:.1f} min)", flush=True)
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ffmpeg failed")
    words = sum(len((b.get("say") or b.get("line") or "").split()) for b in story["beats"])
    winner_frames = {}
    try:
        story_rel = Path(a.story).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        story_rel = str(a.story)
    side = {"title": story["title"], "campaign": a.campaign, "kind": a.kind, "story": story_rel,
            "hook": spoken_text(story["beats"][0].get("say") or story["beats"][0].get("line") or ""),
            "theme": story.get("theme", ""), "mood": story.get("mood", "mystery"), "premise": story.get("premise", ""),
            "duration": round(total, 2), "words": words, "beats": len(story["beats"]),
            "sets": sorted({p["set"] for p in plans}), "series": story.get("series"), "part": story.get("part"), "part1_posted": story.get("part1_posted"),
            "caption_hint": story.get("caption", ""), "topic_tag": story.get("topic_tag", "#storytime"),
            "format": story.get("format", "short"), "headline": story.get("headline"),
            "transcript": " ".join(spoken_text(b.get("say") or b.get("line") or "") for b in story["beats"]),
            "voice_engine": "chatterbox" if any(v.get("engine") == "chatterbox" for v in voiced) else "kokoro",
            "ai_generated": True, "render_minutes": round((time.time() - t0) / 60, 1), "shots_fixed": nfix}
    out.with_suffix(".json").write_text(json.dumps(side, indent=1))
    print(json.dumps({"video": str(out), "duration": round(total, 1), "words": words,
                      "minutes": round((time.time() - t0) / 60, 1), "warnings": warns,
                      "physics": [n for p in plans for n in p["notes"]]}, indent=1))


def cmd_doctor(a):
    """Check everything the factory needs and say plainly what's missing."""
    report = {}
    try:
        import moderngl
        ctx = moderngl.create_standalone_context(backend="egl", require=330)
        report["opengl"] = f"ok ({ctx.info.get('GL_RENDERER')})"
        ctx.release()
    except Exception as e:
        report["opengl"] = (f"FAILED: {type(e).__name__}: {e}. Fix: pip install --break-system-packages moderngl "
                            "glcontext; the workspace needs Mesa's libEGL (ldconfig -p | grep libEGL)")
    try:
        import story_maker as sm
        n = sm.KokoroNarrator(load_cfg().get("narrator", "am_adam"), 1.2)
        au = n.say("Test.")
        report["voice"] = f"ok ({len(au) / n.rate:.1f}s test clip)"
    except Exception as e:
        report["voice"] = f"FAILED: {type(e).__name__}: {e}. Fix: pip install --break-system-packages kokoro-onnx==0.6.1 soundfile"
    try:
        import imageio_ffmpeg
        ff = "/usr/local/bin/ffmpeg" if Path("/usr/local/bin/ffmpeg").exists() else imageio_ffmpeg.get_ffmpeg_exe()
        out = subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        report["ffmpeg"] = "ok" if "subtitles" in out else f"WARNING: {ff} has no subtitles filter (captions need libass)"
    except Exception as e:
        report["ffmpeg"] = f"FAILED: {e}"
    try:
        import asr
        asr.recognizer()
        report["recogniser"] = "ok"
    except Exception as e:
        report["recogniser"] = f"not available ({e}); narration retakes are skipped"
    report["ok"] = not any(str(v).startswith("FAILED") for v in report.values())
    print(json.dumps(report, indent=1))
    sys.exit(0 if report["ok"] else 1)


def cmd_list(a):
    print(json.dumps({"sets": list(SET_NAMES), "acts": list(ACTS), "faces": list(EXPRESSIONS), "shots": list(SHOTS),
                      "fx": list(FX), "sfx": list(SFX), "moods": list(MOODS)}, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("story")
    c.set_defaults(fn=cmd_check)
    s = sub.add_parser("stills")
    s.add_argument("story")
    s.add_argument("--beats", help="comma list of beat numbers (1-based)")
    s.add_argument("--out")
    s.add_argument("--res", default=540)
    s.add_argument("--no-voice", action="store_true", help="estimate timings instead of voicing (faster)")
    s.add_argument("--no-fix", action="store_true", help="show shots as written, without the blank-shot check")
    s.set_defaults(fn=cmd_stills)
    m = sub.add_parser("make")
    m.add_argument("story")
    m.add_argument("--out", default=str(ROOT / "queue"))
    m.add_argument("--campaign", default="block-stories")
    m.add_argument("--kind", default="blockstory", help="sidecar kind (course explainers: course)")
    m.add_argument("--res", default=load_cfg().get("render_width", 720))
    m.add_argument("--preset", default="veryfast")
    m.set_defaults(fn=cmd_make)
    ph = sub.add_parser("physics", help="list floating/overlapping people the renderer fixes, and what the JSON must fix")
    ph.add_argument("story")
    ph.set_defaults(fn=cmd_physics)
    dr = sub.add_parser("doctor")
    dr.set_defaults(fn=cmd_doctor)
    ls = sub.add_parser("list")
    ls.set_defaults(fn=cmd_list)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
