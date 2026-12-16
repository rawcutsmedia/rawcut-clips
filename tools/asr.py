#!/usr/bin/env python3
"""Speech recogniser (sherpa-onnx, NeMo Parakeet) that block_story.py uses to check every narrated line
and re-record slurred ones. The model downloads from GitHub once into $CLIPKIT_WORK/asr."""
import os
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

WORK = Path(os.environ.get("CLIPKIT_WORK", Path.home() / "rawcut-work"))
ASR_NAME = "sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8"
ASR_URL = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/{ASR_NAME}.tar.bz2"

_REC = None


def recognizer():
    global _REC
    if _REC:
        return _REC
    try:
        import sherpa_onnx
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "sherpa-onnx", "soundfile"],
                       check=True)
        import sherpa_onnx
    mdir = WORK / "asr" / ASR_NAME
    if not (mdir / "tokens.txt").exists():
        (WORK / "asr").mkdir(parents=True, exist_ok=True)
        tb = WORK / "asr" / f"{ASR_NAME}.tar.bz2"
        print("downloading the speech model once (~480 MB)...", flush=True)
        urllib.request.urlretrieve(ASR_URL, tb)
        with tarfile.open(tb) as t:
            t.extractall(WORK / "asr")
        tb.unlink()
    _REC = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(mdir / "encoder.int8.onnx"), decoder=str(mdir / "decoder.int8.onnx"),
        joiner=str(mdir / "joiner.int8.onnx"), tokens=str(mdir / "tokens.txt"),
        model_type="nemo_transducer", num_threads=max(1, os.cpu_count() or 1))
    return _REC
