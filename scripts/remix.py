#!/usr/bin/env python3
"""RVC / SVC 翻唱干声的混音脚本（通用参数化版）。

链路（实测调出）：
    干声 → 90 Hz 高通 → EQ（2.8k +3 dB Q1、1.2k +1 dB、5k shelf +2 dB）
        → 3:1 压缩（阈值 −24 dB）→ 立体声混响（RT60 0.9 s，湿 0.2）
        → 按「有效 RMS 比伴奏高 5 dB」定人声增益 → 伴奏 −3 dB 侧链闪避
        → 峰值限幅 −1 dBFS（ceiling 0.891）
只出 wav（PCM_16），不导 mp3。

用法：
    python scripts/remix.py <干声.wav> "伴奏名=伴奏路径" ["伴奏名2=伴奏路径2" ...] \
        [--out-dir output] [--song 歌名] [--prefix RVCv1]

输出：<out-dir>/[<prefix>-]<song>-<伴奏名>.wav
    --song   默认取干声文件名（去掉扩展名）
    --prefix 可选版本前缀（如 RVCv1 / RVCv2 / SeedVCv3）

依赖：numpy、scipy、soundfile。
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import minimum_filter1d
from scipy.signal import butter, lfilter, resample_poly, sosfilt


def db(x):
    return 20 * np.log10(x + 1e-12)


def biquad_peak(fs, f0, gdb, q):
    a_gain = 10 ** (gdb / 40)
    w0 = 2 * np.pi * f0 / fs
    al = np.sin(w0) / (2 * q)
    c = np.cos(w0)
    b = np.array([1 + al * a_gain, -2 * c, 1 - al * a_gain])
    a = np.array([1 + al / a_gain, -2 * c, 1 - al / a_gain])
    return b / a[0], a / a[0]


def biquad_highshelf(fs, f0, gdb, s=1.0):
    a_gain = 10 ** (gdb / 40)
    w0 = 2 * np.pi * f0 / fs
    al = np.sin(w0) / 2 * np.sqrt((a_gain + 1 / a_gain) * (1 / s - 1) + 2)
    c = np.cos(w0)
    sq = np.sqrt(a_gain)
    b = np.array([
        a_gain * ((a_gain + 1) + (a_gain - 1) * c + 2 * sq * al),
        -2 * a_gain * ((a_gain - 1) + (a_gain + 1) * c),
        a_gain * ((a_gain + 1) + (a_gain - 1) * c - 2 * sq * al),
    ])
    a = np.array([
        (a_gain + 1) - (a_gain - 1) * c + 2 * sq * al,
        2 * ((a_gain - 1) - (a_gain + 1) * c),
        (a_gain + 1) - (a_gain - 1) * c - 2 * sq * al,
    ])
    return b / a[0], a / a[0]


def smooth_env(sig, sr, win_s):
    h = max(1, int(win_s * sr))
    k = np.ones(h) / h
    return np.sqrt(np.convolve(sig.astype(np.float64) ** 2, k, mode="same") + 1e-12)


def active_rms(sig, sr, thr_rel=0.03):
    e = smooth_env(sig, sr, 0.05)
    act = e > e.max() * thr_rel
    return db(np.sqrt((sig[act] ** 2).mean())) if act.any() else -99


def reverb_stereo(v, sr, rt60=0.9, wet=0.2, seed=7):
    rng = np.random.default_rng(seed)
    n = int(rt60 * sr)
    t = np.arange(n) / sr
    outs = []
    for _ in range(2):
        ir = rng.standard_normal(n) * np.exp(-6.9 * t / rt60)
        ir = np.concatenate([[0.0], ir[: int(0.08 * sr)]])
        ir /= np.sqrt((ir ** 2).sum())
        w = np.convolve(v, ir, mode="full")[: len(v)]
        outs.append(v + wet * w)
    return np.stack(outs, 1)


def limiter(mix, sr, ceil=0.891, look_ms=5.0):
    k = max(1, int(look_ms * sr / 1000))
    env = np.abs(mix).max(1) + 1e-12
    g = np.minimum(1.0, ceil / env)
    rel = np.exp(-1.0 / (0.05 * sr))
    gs = np.empty_like(g)
    cur = 1.0
    for i in range(len(g)):
        cur = min(g[i], cur * rel + g[i] * (1 - rel)) if g[i] < cur else min(1.0, cur + (g[i] - cur) * (1 - rel))
        gs[i] = cur
    gl = minimum_filter1d(gs, size=2 * k + 1, mode="nearest")
    gl = np.concatenate([gl[k:], np.full(k, gl[-1])])
    out = mix * gl[:, None]
    pk = np.abs(out).max()
    if pk > ceil:
        out *= ceil / pk
    return out


def to_stereo(sig):
    return sig if sig.ndim == 2 else np.stack([sig, sig], 1)


def main():
    ap = argparse.ArgumentParser(description="Remix an RVC/SVC vocal take with one or more backing tracks")
    ap.add_argument("vocal", help="翻唱干声 wav（48k RVC 输出或 44.1k SVC 输出均可）")
    ap.add_argument("accs", nargs="+", help='伴奏，格式 "伴奏名=路径"（可多组，每组出一份 wav）')
    ap.add_argument("-o", "--out-dir", default="output", help="输出目录（默认 output）")
    ap.add_argument("--song", default=None, help="歌名标签（默认取干声文件名）")
    ap.add_argument("--prefix", default="", help="版本前缀，如 RVCv1（默认不加）")
    args = ap.parse_args()

    accs = {}
    for item in args.accs:
        if "=" not in item:
            ap.error(f'伴奏要写成 "伴奏名=路径"：{item}')
        name, path = item.split("=", 1)
        accs[name.strip()] = path.strip()

    vc, sr = sf.read(args.vocal, dtype="float32")
    if vc.ndim > 1:
        vc = vc.mean(1)
    song = args.song or Path(args.vocal).stem
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    x = sosfilt(butter(2, 90, "highpass", fs=sr, output="sos"), vc).astype(np.float64)
    for b_, a_ in (biquad_peak(sr, 2800, 3.0, 1.0), biquad_peak(sr, 1200, 1.0, 1.0), biquad_highshelf(sr, 5000, 2.0)):
        x = lfilter(b_, a_, x)

    env = smooth_env(x, sr, 0.03)
    env_db = db(env)
    ratio, thr = 3.0, -24.0
    gr_db = np.where(env_db > thr, -(1 - 1 / ratio) * (env_db - thr), 0.0)
    win = int(0.05 * sr)
    gr_db = np.convolve(gr_db, np.ones(win) / win, mode="same")
    x_comp = x * 10 ** (gr_db / 20)

    for tag, acc_path in accs.items():
        acc, sr2 = sf.read(acc_path, dtype="float32")
        if sr2 != sr:
            acc = resample_poly(acc, sr, sr2, axis=0).astype("float32")
        acc = to_stereo(acc).astype(np.float64)
        a = acc.mean(1).astype(np.float64)
        a_rms = db(np.sqrt((a ** 2).mean()))
        g = 10 ** ((a_rms + 5.0 - active_rms(x_comp, sr)) / 20)
        v = x_comp * g

        pv = smooth_env(v, sr, 0.04)
        pn = np.clip(pv / (np.percentile(pv, 95) + 1e-9), 0, 1)
        pn = np.convolve(pn, np.ones(int(0.12 * sr)) / int(0.12 * sr), mode="same")
        duck = 10 ** (-3.0 * pn / 20)

        av = reverb_stereo(v, sr)
        n = min(len(a), len(av))
        mix = av[:n] + acc[:n] * duck[:n, None]
        mix = limiter(mix, sr)

        fname = f"{args.prefix + '-' if args.prefix else ''}{song}-{tag}.wav"
        out_wav = out_dir / fname
        sf.write(str(out_wav), mix.astype("float32"), sr, subtype="PCM_16")
        print(f"{tag}: 人声增益 {db(g):+.1f} dB | 平均压缩 {np.mean(gr_db[env_db > thr]) if (env_db > thr).any() else 0:.1f} dB"
              f" | 伴奏RMS {a_rms:.1f} | 成品RMS {db(np.sqrt((mix ** 2).mean())):.1f} dBFS"
              f" | peak {db(np.abs(mix).max()):.1f} dBFS | {out_wav}")


if __name__ == "__main__":
    main()