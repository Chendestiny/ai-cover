#!/usr/bin/env python3
"""BS-RoFormer（audio-separator）人声 / 伴奏分离封装。

在装有 audio-separator 的环境里跑（放在独立 venv 里，别装进 RVC 的训练环境）：

    python scripts/separate_vocals.py cover/song.wav \
        --model-dir tmp/audio-separator-models --out-dir cover/separated

或直接用那个 venv 的 python：
    tmp/audio-separator-venv/Scripts/python.exe scripts/separate_vocals.py ...

行为：
- 有 NVIDIA CUDA 时 audio-separator 自动走 GPU（CLI 没有 --device 参数）；
- 输入先复制成 ASCII 临时名，TEMP/TMP/TMPDIR 指到 ASCII 目录，规避 Windows 下
  pydub 因中文输入名写临时文件失败（"No usable temporary directory found"）；
- 输出统一命名为 <stem>-vocals.wav 与 <stem>-instrumental.wav。

依赖：audio-separator==0.49.2（模型 ckpt + 同名 yaml 放 --model-dir，首次运行还会下载
download_checks.json）。Windows 上还需要 ffmpeg.exe（用 --ffmpeg-dir 把它的目录加进 PATH）。
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

DEFAULT_MODEL = "model_bs_roformer_ep_317_sdr_12.9755.ckpt"


def ascii_safe(text: str) -> str:
    return text.encode("ascii", "ignore").decode("ascii") or "tmp"


def find_output(work_out: Path, keyword: str) -> Path | None:
    hits = [p for p in work_out.glob("*.wav") if keyword.lower() in p.name.lower()]
    if not hits:
        return None
    return max(hits, key=lambda p: p.stat().st_size)


def main() -> int:
    ap = argparse.ArgumentParser(description="BS-RoFormer vocal/instrumental separation (audio-separator wrapper)")
    ap.add_argument("input", help="原曲 wav（无损最好）")
    ap.add_argument("--out-dir", default=None, help="输出目录（默认：<输入目录>/separated）")
    ap.add_argument("--model", default=DEFAULT_MODEL, help=f"模型文件名（默认 {DEFAULT_MODEL}）")
    ap.add_argument("--model-dir", default="tmp/audio-separator-models", help="模型目录（ckpt + yaml）")
    ap.add_argument("--audio-separator", default=os.environ.get("AUDIO_SEPARATOR", "audio-separator"),
                    help="audio-separator 可执行文件（默认从 PATH 找，或设 AUDIO_SEPARATOR）")
    ap.add_argument("--tmp-dir", default=None, help="ASCII 可写临时目录（默认用系统临时目录）")
    ap.add_argument("--ffmpeg-dir", default=None, help="ffmpeg.exe 所在目录（Windows 下加到本次 PATH 首位）")
    ap.add_argument("--output-format", default="WAV", choices=["WAV", "FLAC"])
    args = ap.parse_args()

    src = Path(args.input).expanduser().resolve()
    if not src.is_file():
        ap.error(f"输入不存在：{src}")
    out_dir = Path(args.out_dir).expanduser().resolve() if args.out_dir else src.parent / "separated"
    out_dir.mkdir(parents=True, exist_ok=True)
    model_dir = Path(args.model_dir).expanduser().resolve()

    exe = args.audio_separator
    if os.sep not in exe and not Path(exe).exists():
        found = shutil.which(exe)
        if not found:
            print(f"[error] 找不到 audio-separator（{exe}）。请在装了 audio-separator 的环境里跑，或用 --audio-separator 指定路径。",
                  file=sys.stderr)
            return 2

    base = Path(args.tmp_dir).expanduser().resolve() if args.tmp_dir else Path(tempfile.gettempdir())
    base.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="as_sep_", dir=str(base)))
    work_in = work / "input.wav"
    work_out = work / "out"
    work_tmp = work / "tmp"
    work_out.mkdir()
    work_tmp.mkdir(exist_ok=True)
    shutil.copyfile(src, work_in)

    env = os.environ.copy()
    env["TEMP"] = env["TMP"] = env["TMPDIR"] = str(work_tmp)
    if args.ffmpeg_dir:
        env["PATH"] = str(Path(args.ffmpeg_dir).expanduser().resolve()) + os.pathsep + env.get("PATH", "")

    cmd = [
        exe, str(work_in),
        "--model_filename", args.model,
        "--model_file_dir", str(model_dir),
        "--output_dir", str(work_out),
        "--output_format", args.output_format,
        "--log_level", "info",
    ]
    print("[run]", " ".join(cmd))
    t0 = time.time()
    rc = subprocess.run(cmd, env=env).returncode
    elapsed = time.time() - t0
    if rc != 0:
        print(f"[error] audio-separator 退出码 {rc}（耗时 {elapsed:.1f}s）", file=sys.stderr)
        shutil.rmtree(work, ignore_errors=True)
        return rc

    stem = src.stem
    targets = {"vocals": find_output(work_out, "vocals"), "instrumental": find_output(work_out, "instrumental")}
    if not all(targets.values()):
        print(f"[error] 没找到两轨输出，work_out = {list(work_out.glob('*'))}", file=sys.stderr)
        return 3
    for kind, path in targets.items():
        dest = out_dir / f"{stem}-{kind}{path.suffix.lower()}"
        shutil.move(str(path), str(dest))
        print(f"[ok] {kind}: {dest}")

    shutil.rmtree(work, ignore_errors=True)
    print(f"[done] {elapsed:.1f}s -> {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())