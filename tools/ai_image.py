#!/usr/bin/env python3
"""Free AI pictures for every video tool: Cloudflare Workers AI (FLUX models).

Cloudflare gives every account 10,000 free "neurons" a day (resets 00:00 UTC). On the free Workers plan a
request above that simply fails, so this never costs money. One portrait picture is roughly 60-160 neurons,
so the day's free allowance is roughly 60-170 pictures depending on the model.

Auth (never in this public repo): environment variables CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN,
set as secrets in the cloud environment. The environment's network settings must allow api.cloudflare.com.

Models are tried in the order of config.json -> ai_images.models:
  @cf/black-forest-labs/flux-2-klein-4b   portrait (768x1344), better quality; multipart request
  @cf/black-forest-labs/flux-1-schnell    always 1024x1024 (cropped to 9:16 by the video tools); JSON request

Every picture is cached by (prompt, model, size, seed), so re-renders cost nothing in the same run.
Usage is counted per UTC day in log/ai_images.json (commit it with the factory's other log files), so the
factory and the course reels can share the daily allowance; see `budget`.

    python tools/ai_image.py doctor                      # one real test picture; says exactly what's wrong
    python tools/ai_image.py budget                      # today's estimated use and what's left
    python tools/ai_image.py gen "a red fox in snow" --out fox.png [--seed 7]

Set AI_IMAGE_MOCK=1 to get labelled placeholder pictures instead (layout tests, no network, no quota).

Python: from ai_image import generate, remaining; path, model = generate(prompt, tool="facts", seed=3)
"""
import argparse
import base64
import hashlib
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USAGE = ROOT / "log" / "ai_images.json"
API = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"
DEFAULTS = {
    "models": ["@cf/black-forest-labs/flux-2-klein-4b", "@cf/black-forest-labs/flux-1-schnell"],
    "width": 768, "height": 1344, "steps": 4,
    "daily_neurons": 9500,            # leave a little of the 10,000 free for retries and rounding
    "reserve": {"course": 2000},      # neurons kept back for other tools until they've had their share
    "neurons": {                      # Cloudflare's published rates (per 512x512 tile / per step)
        "@cf/black-forest-labs/flux-1-schnell": {"tile": 4.80, "step": 9.60},
        "@cf/black-forest-labs/flux-2-klein-4b": {"out_tile": 26.05},
    },
}


class ImageError(RuntimeError):
    pass


class QuotaError(ImageError):
    """The day's free allowance is used up (or would be by this picture)."""


def cfg():
    try:
        c = json.loads((ROOT / "config.json").read_text()).get("ai_images", {})
    except Exception:
        c = {}
    out = {**DEFAULTS, **{k: v for k, v in c.items() if not k.startswith("_")}}
    out["neurons"] = {**DEFAULTS["neurons"], **c.get("neurons", {})}
    return out


def work_dir():
    d = Path(os.environ.get("CLIPKIT_WORK", Path.home() / "rawcut-work")) / "ai_images"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ----------------------------------------------------------------------------- budget

def today():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def load_usage():
    try:
        u = json.loads(USAGE.read_text())
    except Exception:
        u = {}
    keep = sorted(u)[-14:]  # two weeks of history is plenty
    return {k: u[k] for k in keep}


def record(tool, neurons, model):
    u = load_usage()
    d = u.setdefault(today(), {"neurons": 0.0, "images": 0, "by_tool": {}, "models": {}})
    d["neurons"] = round(d["neurons"] + neurons, 1)
    d["images"] += 1
    d["by_tool"][tool] = round(d["by_tool"].get(tool, 0) + neurons, 1)
    d["models"][model] = d["models"].get(model, 0) + 1
    USAGE.parent.mkdir(parents=True, exist_ok=True)
    USAGE.write_text(json.dumps(u, indent=1))


def estimate(model, w, h, steps):
    r = cfg()["neurons"].get(model, {})
    if "out_tile" in r:  # billed per 512x512 tile of output area
        return math.ceil(w * h / (512 * 512)) * r["out_tile"]
    tiles = 4  # flux-1-schnell renders 1024x1024
    return tiles * r.get("tile", 4.8) + steps * r.get("step", 9.6)


def used_today(tool=None):
    d = load_usage().get(today(), {})
    return d.get("by_tool", {}).get(tool, 0.0) if tool else d.get("neurons", 0.0)


def remaining(tool="facts"):
    """Neurons this tool may still spend today (other tools' unspent reserves are held back)."""
    c = cfg()
    left = c["daily_neurons"] - used_today()
    held = sum(max(0.0, v - used_today(t)) for t, v in c.get("reserve", {}).items() if t != tool)
    return max(0.0, left - held)


def per_image(model=None):
    c = cfg()
    m = model or c["models"][0]
    return estimate(m, c["width"], c["height"], c["steps"])


# ----------------------------------------------------------------------------- requests

def _post(url, body, headers, timeout=120):
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", ""), e.read()


def _multipart(fields):
    b = uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    parts.append(f"--{b}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={b}"


def _decode(status, ctype, raw):
    """-> image bytes, or raise ImageError/QuotaError with Cloudflare's own message."""
    if status == 200 and ctype.startswith("image/"):
        return raw
    try:
        data = json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        data = {}
    if status == 200 and data.get("success", True):
        res = data.get("result", data)
        img = res.get("image") if isinstance(res, dict) else None
        if img:
            return base64.b64decode(img.split(",", 1)[-1])
    msg = "; ".join(str(e.get("message", e)) for e in data.get("errors", [])) or raw[:300].decode("utf-8", "replace")
    low = msg.lower()
    if any(k in low for k in ("neuron", "allocation", "quota", "daily", "free tier", "upgrade")):
        raise QuotaError(f"HTTP {status}: {msg}")
    raise ImageError(f"HTTP {status}: {msg}")  # a plain 429 (too fast) is retried by _call


def _call(model, prompt, w, h, steps, seed):
    acct, tok = os.environ.get("CLOUDFLARE_ACCOUNT_ID"), os.environ.get("CLOUDFLARE_API_TOKEN")
    if not acct:
        raise ImageError("CLOUDFLARE_ACCOUNT_ID is not set in this environment "
                         "(add it to the cloud environment; never commit it)")
    url = API.format(account=acct, model=model)
    # No token variable: the cloud proxy adds the Authorization header for api.cloudflare.com (CLAUDE.md).
    head = {"Authorization": f"Bearer {tok}"} if tok else {}
    if "flux-2" in model:
        fields = {"prompt": prompt, "width": w, "height": h}
        if seed is not None:
            fields["seed"] = seed
        body, ctype = _multipart(fields)
        head["Content-Type"] = ctype
    else:
        payload = {"prompt": prompt, "steps": min(8, int(steps))}  # flux-1-schnell rejects "seed"
        body = json.dumps(payload).encode()
        head["Content-Type"] = "application/json"
    last = None
    for attempt in range(3):
        try:
            return _decode(*_post(url, body, head))
        except QuotaError:
            raise
        except ImageError as e:
            last = e
            if "HTTP 4" in str(e) and not any(c in str(e) for c in ("HTTP 408", "HTTP 429")):
                break  # a bad request won't get better by waiting
        except Exception as e:  # network hiccup
            last = ImageError(str(e))
        time.sleep(3 * (attempt + 1))
    raise last


def _mock(prompt, w, h, seed, out):
    """A labelled gradient placeholder (for layout tests without the network or quota)."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    rng = np.random.default_rng(int(hashlib.sha1(f"{prompt}{seed}".encode()).hexdigest()[:8], 16))
    a, b = rng.integers(20, 200, 3), rng.integers(20, 200, 3)
    t = np.linspace(0, 1, h)[:, None, None]
    img = (a * (1 - t) + b * t).astype(np.uint8).repeat(w, axis=1)
    im = Image.fromarray(img)
    d = ImageDraw.Draw(im)
    for k in range(6):  # a few shapes so camera moves are visible
        x, y, r = rng.integers(0, w), rng.integers(0, h), rng.integers(40, 160)
        d.ellipse([x - r, y - r, x + r, y + r], outline=tuple(int(v) for v in rng.integers(150, 255, 3)), width=8)
    try:
        f = ImageFont.truetype(str(ROOT / "fonts" / "Inter-SemiBold.ttf"), 34)
    except Exception:
        f = None
    words, line, lines = prompt.split()[:24], "", []
    for wd in words:
        if len(line) + len(wd) > 26:
            lines.append(line)
            line = ""
        line += wd + " "
    lines.append(line)
    d.multiline_text((40, h // 2 - 120), "MOCK\n" + "\n".join(lines), fill=(255, 255, 255), font=f, spacing=8)
    im.save(out)


def generate(prompt, tool="facts", seed=None, width=None, height=None, style=""):
    """One picture -> (png path, model). Raises QuotaError when the free allowance is used up,
    ImageError when no model could make it (the message names each model's error)."""
    c = cfg()
    w, h = int(width or c["width"]), int(height or c["height"])
    full = f"{prompt.rstrip(' .')}. {style}".strip() if style else prompt
    models = ["mock"] if os.environ.get("AI_IMAGE_MOCK") else c["models"]
    errors = []
    for model in models:
        key = hashlib.sha1(f"{full}|{model}|{w}x{h}|{seed}".encode()).hexdigest()[:16]
        out = work_dir() / f"{key}.png"
        if out.exists():
            return out, model
        if model == "mock":
            _mock(full, w, h, seed, out)
            return out, model
        cost = estimate(model, w, h, c["steps"])
        if cost > remaining(tool):
            raise QuotaError(f"today's free image allowance for '{tool}' is used up "
                             f"({used_today():.0f}/{c['daily_neurons']} neurons; this picture needs ~{cost:.0f})")
        try:
            raw = _call(model, full, w, h, c["steps"], seed)
        except QuotaError:
            raise
        except ImageError as e:
            errors.append(f"{model.split('/')[-1]}: {e}")
            continue
        from PIL import Image
        import io
        Image.open(io.BytesIO(raw)).convert("RGB").save(out)
        record(tool, cost, model)
        return out, model
    raise ImageError("no AI picture (" + " | ".join(errors) + ")")


# ----------------------------------------------------------------------------- CLI

def cmd_doctor(a):
    c = cfg()
    rep = {"account_id_set": bool(os.environ.get("CLOUDFLARE_ACCOUNT_ID")),
           "api_token_set": bool(os.environ.get("CLOUDFLARE_API_TOKEN")),
           "models": c["models"], "today_used_neurons": used_today(), "daily_neurons": c["daily_neurons"]}
    if not rep["account_id_set"]:
        rep["fix"] = ("Add CLOUDFLARE_ACCOUNT_ID to the cloud environment, and the API token as a variable or as a "
                      "network secret for api.cloudflare.com.")
        print(json.dumps(rep, indent=1))
        sys.exit(1)
    results = {}
    for m in c["models"]:
        t0 = time.time()
        try:
            raw = _call(m, "a small red paper boat on calm blue water, soft morning light", c["width"], c["height"],
                        c["steps"], 1)
            from PIL import Image
            import io
            im = Image.open(io.BytesIO(raw))
            results[m] = {"ok": True, "size": im.size, "seconds": round(time.time() - t0, 1)}
            record("doctor", estimate(m, c["width"], c["height"], c["steps"]), m)
        except Exception as e:
            msg = str(e)
            hint = ""
            if "403" in msg or "401" in msg or "uthent" in msg:
                hint = "token lacks Workers AI permission or is wrong"
            elif "urlopen" in msg or "Tunnel" in msg or "403 Forbidden" in msg or "resolve" in msg:
                hint = "allow api.cloudflare.com in the environment's network settings"
            results[m] = {"ok": False, "error": msg[:300], "hint": hint}
    rep["results"] = results
    rep["per_image_neurons"] = {m: round(estimate(m, c["width"], c["height"], c["steps"]), 1) for m in c["models"]}
    print(json.dumps(rep, indent=1))
    sys.exit(0 if any(r["ok"] for r in results.values()) else 1)


def cmd_budget(a):
    c = cfg()
    per = per_image()
    print(json.dumps({"date_utc": today(), "used": used_today(), "daily_neurons": c["daily_neurons"],
                      "by_tool": load_usage().get(today(), {}).get("by_tool", {}),
                      "left_for": {t: round(remaining(t)) for t in ("facts", "course")},
                      "pictures_left_for": {t: int(remaining(t) // per) for t in ("facts", "course")},
                      "neurons_per_picture": round(per, 1)}, indent=1))


def cmd_gen(a):
    p, m = generate(a.prompt, tool=a.tool, seed=a.seed)
    if a.out:
        Path(a.out).write_bytes(Path(p).read_bytes())
    print(json.dumps({"image": a.out or str(p), "model": m}))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)
    sub.add_parser("budget").set_defaults(fn=cmd_budget)
    g = sub.add_parser("gen")
    g.add_argument("prompt")
    g.add_argument("--out")
    g.add_argument("--seed", type=int)
    g.add_argument("--tool", default="facts")
    g.set_defaults(fn=cmd_gen)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
