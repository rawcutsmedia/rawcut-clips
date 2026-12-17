#!/usr/bin/env python3
"""Real sound effects for every video tool: a curated part of Wyzowl's SFX Kit (CC0 1.0, no credit needed),
in assets/sfx/kit/ (137 mastered sounds, mono FLAC). Replaces the synthesized effects, which sound fake.

Every sound in assets/sfx/kit/sounds.json has a sync point (`sync.at`): the moment in the file that should meet
the moment on screen (a whoosh's peak, a pop's snap, the end of a riser). So:

    import sfx_kit
    sfx_kit.place(buf, "pop-medium-in", at=3.20, sr=24000, gain=0.8)   # its snap lands exactly at 3.20 s
    sfx_kit.pick("cut", rng)                                             # a fitting id for a moment

Moments (see MOMENTS): cut, cut_big, callout, label, chip, headline, reveal_build (a riser that ends ON the
moment), payoff, land, wrong, count, scale, end. The old effect names that block_story.sfx() takes ("whoosh",
"pop", "ding", "boom", "riser", ...) are mapped too (`legacy`), so every tool that calls bs.sfx() gets the real
sounds without changes; set RAWCUT_SYNTH_SFX=1 to hear the old synthesized ones.

    python tools/sfx_kit.py list [moment]     # what's available
"""
import json
import os
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "assets" / "sfx" / "kit"

MOMENTS = {
    "cut": ["whoosh-fast-soft", "whoosh-fast-medium", "swish-soft", "swish-medium", "swipe-fast-soft"],
    "cut_big": ["whoosh-medium-medium", "whoosh-medium-hard", "reverse-whoosh-short-soft", "whoosh-fast-hard"],
    "callout": ["pop-medium-in", "pop-large-in", "pop-medium-bubble"],
    "label": ["pop-small-in", "pop-small-bubble", "click-tap-medium"],
    "chip": ["click-hover-soft", "pop-small-in", "digital-blip-subtle"],
    "headline": ["impact-medium-soft", "impact-deep-soft", "boom-hit-soft"],
    "reveal_build": ["riser-1s-soft", "riser-1s-strong", "reverse-whoosh-medium-soft"],
    "payoff": ["shimmer-short-bright", "tone-ding-mid", "notification-success-soft", "shimmer-medium-bright"],
    "land": ["impact-light-firm", "impact-medium-firm", "data-number-land"],
    "wrong": ["notification-failure-knock", "notification-error-soft"],
    "count": ["data-countup-short", "data-countup-medium"],
    "scale": ["transform-grow", "move-zoom-in", "whoosh-slow-soft"],
    "end": ["sting-minimal-short", "sting-warm-short", "shimmer-short-soft"],
}

# old block_story effect name -> kit sounds; offset = where the sound's sync point lands after the call time
LEGACY = {
    "whoosh": (["whoosh-fast-soft", "whoosh-medium-soft", "swish-soft", "whoosh-fast-medium"], 0.17),
    "pop": (["pop-medium-in", "pop-small-in", "pop-medium-bubble"], 0.0),
    "ding": (["tone-ding-mid", "tone-ding-high", "notification-success-soft"], 0.0),
    "bell": (["notification-success-chime", "props-shop-bell", "tone-ding-high"], 0.0),
    "thud": (["impact-medium-soft", "impact-heavy-soft", "impact-deep-soft"], 0.0),
    "crunch": (["impact-heavy-firm", "impact-medium-hard"], 0.0),
    "boom": (["boom-hit-medium", "boom-hit-soft", "cinematic-drum-big"], 0.0),
    "slam": (["impact-deep-hard", "cinematic-slam-big"], 0.0),
    "gasp_hit": (["cinematic-drum-big", "impact-deep-firm"], 0.0),
    "riser": (["riser-1s-soft", "riser-2s-soft", "riser-1s-strong"], None),  # None: keep the build from its start
    "magic": (["appear-materialise", "shimmer-medium-sparkle", "appear-burst"], 0.0),
    "cash": (["money-register", "money-coin-drop"], 0.0),
    "glitch": (["digital-glitch-clear", "digital-glitch-subtle"], 0.0),
    "zap": (["digital-glitch-clear", "digital-power-up"], 0.0),
    "splash": (["props-splash"], 0.0),
    "alarm": (["time-alarm", "notification-alert-soft"], 0.0),
    "tick": (["time-stopwatch", "time-clock-fast"], 0.0),
    "knock": (["notification-failure-knock", "foley-wood-touch"], 0.0),
    "door": (["mechanical-lock-light", "props-book-close"], 0.0),
    "cheer_crowd": (["celebration-applause-small", "celebration-popper"], 0.0),
}


LEGACY_LUFS = -14.0  # loudness the mapped sounds are brought to (callers then scale them as before)


def enabled():
    return not os.environ.get("RAWCUT_SYNTH_SFX") and (KIT / "sounds.json").exists()


@lru_cache(maxsize=1)
def index():
    data = json.loads((KIT / "sounds.json").read_text(encoding="utf-8"))
    return {s["id"]: s for s in data["sounds"]}


@lru_cache(maxsize=256)
def _audio(sid, sr):
    import soundfile as sf
    x, r = sf.read(str(KIT / index()[sid]["file"]), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if r != sr:
        from math import gcd
        from scipy.signal import resample_poly
        g = gcd(int(sr), int(r))
        x = resample_poly(x, int(sr) // g, int(r) // g).astype(np.float32)
    return x


def get(sid, sr):
    """(audio at `sr`, sync seconds) for one sound id."""
    s = index()[sid]
    return _audio(sid, int(sr)).copy(), float(s.get("sync", {}).get("at", 0.0))


def available(ids):
    have = index()
    return [i for i in ids if i in have]


def pick(moment, rng, avoid=()):
    """A sound id for a moment, varied by rng and never the one in `avoid` when there's a choice."""
    ids = available(MOMENTS.get(moment, [])) or available(MOMENTS["cut"])
    pool = [i for i in ids if i not in avoid] or ids
    return pool[int(rng.integers(len(pool)))]


def place(buf, sid, at, sr, gain=1.0):
    """Add sound `sid` to `buf` so that its sync point lands at `at` seconds. Returns the id."""
    x, sync = get(sid, sr)
    a = int(round((at - sync) * sr))
    if a < 0:
        x, a = x[-a:], 0
    e = min(len(x), len(buf) - a)
    if e > 0:
        buf[a:a + e] += x[:e] * gain
    return sid


def legacy(name, rng, sr):
    """The kit version of an old block_story.sfx() name, shaped so callers' timing still lands; None if unmapped."""
    if not enabled() or name not in LEGACY:
        return None
    ids, offset = LEGACY[name]
    ids = available(ids)
    if not ids:
        return None
    sid = ids[int(rng.integers(len(ids)))]
    x, sync = get(sid, sr)
    meta = index()[sid]
    # one loudness for every mapped sound (the kit varies by intensity tier), matching the old effects' level
    g = 10 ** ((LEGACY_LUFS - float(meta.get("level", {}).get("lufs", LEGACY_LUFS))) / 20)
    if offset is None:  # builds (risers): start where the sound becomes audible
        return x[int(float(meta.get("timing", {}).get("audible_start", 0.0)) * sr):] * g
    shift = int(round((sync - offset) * sr))
    x = x[shift:] if shift >= 0 else np.concatenate([np.zeros(-shift, np.float32), x])
    return x * g


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "list":
        if len(sys.argv) > 2:
            print(json.dumps(available(MOMENTS.get(sys.argv[2], [])), indent=1))
        else:
            print(json.dumps({m: available(v) for m, v in MOMENTS.items()}, indent=1))
            print(f"{len(index())} sounds in {KIT.relative_to(ROOT)}; legacy names: {', '.join(LEGACY)}")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
