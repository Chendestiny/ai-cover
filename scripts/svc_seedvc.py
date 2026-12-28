#!/usr/bin/env python3
"""Seed-VC zero-shot singing voice conversion (SVC) wrapper.

Calls Seed-VC's upstream `inference.py` with the settings recommended for singing
(f0-condition True, auto-f0-adjust False, diffusion steps 30-50).

    python scripts/svc_seedvc.py --source cover/separated/song-vocals.wav \
        --target cover/dry/ref.wav --out-dir cover/svc_out --steps 30

Requires the Seed-VC repo cloned locally (default: tmp/SeedVC, gitignored) with its
dependencies installed (its own .venv). Use --python to point at that interpreter:

    python scripts/svc_seedvc.py ... --python tmp/SeedVC/.venv/bin/python

Notes:
- --source must be the ORIGINAL singer's vocal (separated vocals), not your own dry take.
- --target is a 1-30 s clean dry reference of your own voice.
- The first run downloads the model from Hugging Face; if HF is unreachable we set
  HF_ENDPOINT=https://hf-mirror.com unless you already exported HF_ENDPOINT.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser(description="Seed-VC zero-shot SVC wrapper (singing mode)")
    ap.add_argument("--source", required=True, help="原唱人声 wav（分离得到的 vocals）")
    ap.add_argument("--target", required=True, help="参考干音 wav（本人 1–30 s 干净干音）")
    ap.add_argument("--out-dir", default="cover/svc_out", help="输出目录（默认 cover/svc_out）")
    ap.add_argument("--repo", default=os.environ.get("SEEDVC_REPO", str(REPO_ROOT / "tmp" / "SeedVC")),
                    help="Seed-VC 仓库目录（默认 tmp/SeedVC）")
    ap.add_argument("--python", default=os.environ.get("SEEDVC_PYTHON", sys.executable),
                    help="运行 inference.py 的 Python（默认当前解释器）")
    ap.add_argument("--steps", type=int, default=30, help="diffusion steps（SVC 推荐 30–50；最快 4–10）")
    ap.add_argument("--length-adjust", type=float, default=1.0)
    ap.add_argument("--cfg", type=float, default=0.7, help="inference-cfg-rate（默认 0.7）")
    ap.add_argument("--semi-tone", type=float, default=0, help="升降半音（默认 0）")
    ap.add_argument("--checkpoint", default="", help="自定义 checkpoint（留空自动下载官方模型）")
    ap.add_argument("--config", default="", help="自定义 config（留空自动下载官方模型）")
    args = ap.parse_args()

    repo = Path(args.repo).expanduser().resolve()
    source = Path(args.source).expanduser().resolve()
    target = Path(args.target).expanduser().resolve()
    out_dir = Path(args.out_dir).expanduser().resolve()
    if not (repo / "inference.py").is_file():
        print(f"[error] 找不到 {repo / 'inference.py'}；先 clone Seed-VC 到 {repo}（或传 --repo）", file=sys.stderr)
        return 2
    for p in (source, target):
        if not p.is_file():
            print(f"[error] 输入不存在：{p}", file=sys.stderr)
            return 2
    out_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        args.python, "inference.py",
        "--source", str(source),
        "--target", str(target),
        "--output", str(out_dir),
        "--diffusion-steps", str(args.steps),
        "--length-adjust", str(args.length_adjust),
        "--inference-cfg-rate", str(args.cfg),
        "--f0-condition", "True",        # SVC 必须
        "--auto-f0-adjust", "False",     # 歌声不要开：会把音高拉到参考音、和伴奏不同调
        "--semi-tone-shift", str(args.semi_tone),
    ]
    if args.checkpoint:
        cmd += ["--checkpoint", args.checkpoint]
    if args.config:
        cmd += ["--config", args.config]

    env = os.environ.copy()
    env.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    print("[run]", " ".join(cmd))
    rc = subprocess.run(cmd, cwd=str(repo), env=env).returncode
    if rc != 0:
        print(f"[error] inference.py 退出码 {rc}", file=sys.stderr)
        return rc
    wavs = sorted(out_dir.glob("*.wav"), key=lambda p: p.stat().st_mtime, reverse=True)
    if wavs:
        print("[ok] newest output:", wavs[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())