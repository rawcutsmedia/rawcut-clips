#!/usr/bin/env python3
"""Look at a finished video the way a reviewer should: a timestamped frame grid with the phone's safe zones
drawn on, the first 3 seconds frame by frame, and the specs and loudness, with plain warnings.

    python tools/video_qa.py queue/<video>.mp4 --out <dir> [--target 30]

Writes <dir>/grid.jpg (a frame every 2 s), <dir>/hook.jpg (first 3 s at 4 fps) and <dir>/report.json.
Guides on the frames: red lines = edges of the TikTok/Reels interface (keep faces, numbers and text inside),
yellow box = the caption band (keep the subject's face and callouts out of it). Works for every tool's output.
"""
import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def ffmpeg():
    return "/usr/local/bin/ffmpeg" if Path("/usr/local/bin/ffmpeg").exists() else __import__("imageio_ffmpeg").get_ffmpeg_exe()


GUIDES = ("drawbox=x=0:y=ih*220/1920-3:w=iw:h=6:color=red@0.9:t=fill,"
          "drawbox=x=0:y=ih*1440/1920-3:w=iw:h=6:color=red@0.9:t=fill,"
          "drawbox=x=iw*940/1080-3:y=0:w=6:h=ih:color=red@0.9:t=fill,"
          "drawbox=x=iw*100/1080:y=ih*{cy}/1920:w=iw*880/1080:h=ih*{ch}/1920:color=yellow@0.9:t=4")


def caption_band(video):
    """(top, height) of the caption band for this video, from its sidecar's kind."""
    try:
        side = json.loads(Path(video).with_suffix(".json").read_text())
    except Exception:
        side = {}
    if side.get("kind") == "fact":
        try:
            cy = int(json.loads((ROOT / "config.json").read_text())["fact_video"].get("caption_y", 1290))
        except Exception:
            cy = 1290
        return cy - 90, 180  # matches fact_video.CAPTION_HALF
    return 1040, 160


def probe(path):
    r = subprocess.run([ffmpeg(), "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    v = re.search(r"Video: (\w+).*?, (\d{2,5})x(\d{2,5}).*?, ([\d.]+) fps", r)
    a = re.search(r"Audio: (\w+)[^,\n]*, (\d+) Hz", r)
    d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r)
    dur = int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)) if d else 0.0
    return {"video_codec": v.group(1) if v else None, "width": int(v.group(2)) if v else 0,
            "height": int(v.group(3)) if v else 0, "fps": float(v.group(4)) if v else 0,
            "audio_codec": a.group(1) if a else None, "sample_rate": int(a.group(2)) if a else None,
            "duration_s": round(dur, 2)}


def loudness(path):
    r = subprocess.run([ffmpeg(), "-hide_banner", "-nostats", "-i", str(path), "-af",
                        "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        return None, None
    j = json.loads(m.group(0))
    return float(j["input_i"]), float(j["input_tp"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--target", type=float, help="intended length in seconds")
    ap.add_argument("--caption-y", type=int, help="top of the caption band (px at 1920); default: from the "
                    "sidecar's kind (fact videos: config fact_video.caption_y), else 1040")
    ap.add_argument("--caption-h", type=int)
    a = ap.parse_args()
    if a.caption_y is None:
        a.caption_y, h = caption_band(a.video)
        a.caption_h = a.caption_h or h
    a.caption_h = a.caption_h or 160
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rep = probe(a.video)
    guides = GUIDES.format(cy=a.caption_y, ch=a.caption_h)
    n = max(1, int(rep["duration_s"] // 2) + (1 if rep["duration_s"] % 2 else 0))
    rows = (n + 4) // 5
    stamp = "drawtext=text='%{pts\\:hms}':x=10:y=10:fontsize=h/24:fontcolor=white:box=1:boxcolor=black@0.7,"
    for st in (stamp, ""):  # drawtext needs a font; fall back to no timestamps
        r = subprocess.run([ffmpeg(), "-v", "error", "-y", "-i", a.video, "-vf",
                            f"fps=1/2,{guides},{st}scale=270:-2,tile=5x{rows}:padding=4", "-frames:v", "1",
                            str(out / "grid.jpg")], capture_output=True, text=True)
        if r.returncode == 0:
            break
    subprocess.run([ffmpeg(), "-v", "error", "-y", "-t", "3", "-i", a.video, "-vf",
                    f"fps=4,{guides},scale=270:-2,tile=4x3:padding=4", "-frames:v", "1", str(out / "hook.jpg")], check=True)
    rep["integrated_lufs"], rep["true_peak_dbtp"] = loudness(a.video)
    w = rep["warnings"] = []
    if (rep["width"], rep["height"]) != (1080, 1920):
        w.append(f"resolution {rep['width']}x{rep['height']}, expected 1080x1920")
    if abs(rep["fps"] - 30) > 0.05:
        w.append(f"fps {rep['fps']}, expected 30")
    if a.target and abs(rep["duration_s"] - a.target) > 0.15 * a.target:
        w.append(f"duration {rep['duration_s']} s vs target {a.target} s")
    if a.caption_y + a.caption_h > 1440:
        w.append(f"caption band ends at y {a.caption_y + a.caption_h}, below the interface line (1440)")
    rep["caption_band"] = [a.caption_y, a.caption_y + a.caption_h]
    if not rep["audio_codec"]:
        w.append("no audio")
    if rep["integrated_lufs"] is not None and not -16 <= rep["integrated_lufs"] <= -11:
        w.append(f"loudness {rep['integrated_lufs']} LUFS (aim -14 to -12)")
    if rep["true_peak_dbtp"] is not None and rep["true_peak_dbtp"] > -0.5:
        w.append(f"true peak {rep['true_peak_dbtp']} dBTP: possible clipping")
    rep["files"] = {"grid": str(out / "grid.jpg"), "hook": str(out / "hook.jpg")}
    (out / "report.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
