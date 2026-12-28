#!/usr/bin/env python3
"""RVC inference helper — runs INSIDE the machine that has the RVC repo
(local NVIDIA CUDA GPU or a GPU cloud instance; conda env `rvc`).

All params go through env vars because Config() calls argparse on sys.argv:

    cd $RVC_REPO
    RVC_MODEL=myvoice.pth \
    RVC_INDEX="$PWD/logs/myvoice/added_IVF100_Flat_nprobe_4_myvoice_v2.index" \
    RVC_IN=$WORK/infer/target_vocal.wav \
    RVC_OUT=$WORK/out/myvoice_vocal_rvc.wav \
    python $WORK/scripts/rvc_infer.py

Env vars:
  RVC_REPO         RVC repo root (default: current working directory)
  RVC_MODEL        model file name inside assets/weights, e.g. myvoice.pth   (required)
  RVC_IN           input audio (must be an in-tune vocal)                    (required)
  RVC_OUT          output wav path                                           (required)
  RVC_INDEX        index file path, logs/<exp>/added_*.index (default: "" = no index)
  RVC_F0UP         pitch shift in semitones (default 0)
  RVC_F0_METHOD    rmvpe | harvest | ... (default rmvpe)
  RVC_INDEX_RATE   (default 0.75)
  RVC_RESAMPLE_SR  (default 0 = keep model sr 48000)
  RVC_RMS          (default 0.25)
  RVC_PROTECT      (default 0.33)
"""
import os
import sys

REPO = os.environ.get("RVC_REPO") or os.getcwd()
os.chdir(REPO)
sys.path.insert(0, REPO)

# Must be set BEFORE importing configs.config / infer.vc.modules (webui.py setdefault's these)
os.environ.setdefault("weight_root", "assets/weights")
os.environ.setdefault("index_root", "logs")
os.environ.setdefault("outside_index_root", "assets/indices")
os.environ.setdefault("rmvpe_root", "assets/rmvpe")  # missing -> KeyError: 'rmvpe_root'

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

from configs.config import Config  # noqa: E402  (its __init__ parses sys.argv — do not pass CLI args)
from infer.vc.modules import VC  # noqa: E402


def env_float(name, default):
    return float(os.environ.get(name, default))


def env_int(name, default):
    return int(os.environ.get(name, default))


def main():
    model = os.environ["RVC_MODEL"]           # file name inside assets/weights
    in_path = os.environ["RVC_IN"]
    out_path = os.environ["RVC_OUT"]
    index = os.environ.get("RVC_INDEX", "")   # logs/<exp>/added_*.index (empty string = no index)
    f0up = env_int("RVC_F0UP", 0)
    f0_method = os.environ.get("RVC_F0_METHOD", "rmvpe")
    index_rate = env_float("RVC_INDEX_RATE", 0.75)
    resample_sr = env_int("RVC_RESAMPLE_SR", 0)
    rms = env_float("RVC_RMS", 0.25)
    protect = env_float("RVC_PROTECT", 0.33)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)

    vc = VC(Config())
    # Newer forks' get_vc(sid, *to_return_protect) returns a 5-tuple when protect args are passed
    # (protect0, protect1, index, index); calling with only sid returns a plain status dict on both
    # old and new versions.
    info = vc.get_vc(model)
    if isinstance(info, tuple):
        info = info[0]
    print("loaded:", info)

    info2, payload = vc.vc_single(
        0, in_path, f0up, f0_method, index, index_rate, resample_sr, rms, protect
    )
    print("status:", info2)
    if payload is None or payload[0] is None:
        raise RuntimeError(f"inference failed: {info2}")
    sr, audio = payload
    # Newer forks return int16-scale samples (peak ~20000+) from vc_single; writing that straight
    # to WAV with an int16 subtype clips. Normalize to [-1, 1] floats first.
    audio = np.asarray(audio)
    peak = float(np.abs(audio).max()) if audio.size else 0.0
    if audio.dtype == np.int16 or (audio.dtype.kind == "i") or peak > 1.5:
        audio = audio.astype(np.float32) / 32768.0
    else:
        audio = audio.astype(np.float32)
    print("done sr=", sr, "shape=", audio.shape, "peak=", float(np.abs(audio).max()))
    sf.write(out_path, audio, sr, subtype="PCM_16")
    print("wrote:", out_path)


if __name__ == "__main__":
    main()