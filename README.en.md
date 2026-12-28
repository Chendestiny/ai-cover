<div align="center">

# ai-cover

*An end-to-end AI cover-song toolkit: BS-RoFormer vocal separation, RVC timbre training & voice conversion, Seed-VC zero-shot fallback, and cover mixing — with runnable scripts, real measurements and pitfalls*

[中文](README.md) · [docs/](docs/README.md) · [scripts/](scripts/README.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![Vocal separation: BS-RoFormer](https://img.shields.io/badge/vocal%20separation-BS--RoFormer-blue.svg)](docs/02-伴奏制作与BS-RoFormer人声分离.md)
[![CPU 30s: 9m49s](https://img.shields.io/badge/CPU%2030s-9m49s-blue.svg)](docs/02-伴奏制作与BS-RoFormer人声分离.md)
[![GPU full song: 2m09s](https://img.shields.io/badge/GPU%20full%20song-2m09s-brightgreen.svg)](docs/02-伴奏制作与BS-RoFormer人声分离.md)
[![RVC: 48k v2](https://img.shields.io/badge/RVC-48k%20v2-orange.svg)](docs/03-RVC音色训练与歌声转换方法论.md)
[![SVC: Seed-VC](https://img.shields.io/badge/SVC-Seed--VC-purple.svg)](docs/05-Seed-VC零样本歌声转换.md)

![Waveforms of a 30-second original mix vs BS-RoFormer separated backing and vocals](docs/images/banner.png)

[Status](#status) · [Pipeline](#pipeline) · [Layout](#layout) · [Quick Start](#quick-start) · [Docs](#docs) · [License](#license)

</div>

---

## Status

The repo now has its full body: runnable scripts + six methodology docs (numbered from 01) + clear folder placeholders.

- **Backing track**: BS-RoFormer (`scripts/separate_vocals.py`) — **30 s on pure CPU takes ≈ 9 min 49 s**; **a full 294 s song takes only 2 min 09 s on an NVIDIA GPU** (144 chunks, RTF 0.44, 100% GPU utilisation, ~3.2 GB VRAM — about 40× faster than CPU). Summing both stems reproduces the original mix to −77.8 dB residual (mathematically complementary, **not** a proof of clean separation). See [02](docs/02-伴奏制作与BS-RoFormer人声分离.md).
- **Voice conversion**: RVC is the main route (`scripts/rvc_train.sh` to train + `scripts/rvc_infer.py` to infer, 48 kHz v2, ~10 min training and ~5 s inference); Seed-VC is the zero-shot fallback (`scripts/svc_seedvc.py`, measured thin and unlike the target, not the main route). See [03](docs/03-RVC音色训练与歌声转换方法论.md), [04](docs/04-RVC与GPU环境部署全流程.md), [05](docs/05-Seed-VC零样本歌声转换.md).
- **Mixing & delivery**: `scripts/remix.py` produces a finished wav in one command (wav only, no mp3 export). See [06](docs/06-翻唱混音与交付.md).
- **Repo placeholders**: `cover/`, `output/` and `SeedVC/` each keep one tracked placeholder (`.gitkeep` / `README.md`); audio, finished covers, model weights and third-party source stay local only.

## Pipeline

```text
original song wav
  └─ 1. vocal separation (BS-RoFormer, GPU first) ──► original vocals.wav + instrumental.wav
        └─ 2. RVC inference (input = original vocals, model = your timbre) ──► converted dry vocal.wav
              └─ 3. mix (EQ / compression / reverb / sidechain ducking / limiter) ──► finished wav (wav only)
  optional: Seed-VC zero-shot conversion instead of RVC (no training, needs a reference dry take)
  training (once): your dry takes → RVC training → timbre model .pth + .index (kept local only)
```

## Layout

```text
ai-cover/
├── README.md / README.en.md    # Chinese / English docs
├── LICENSE · CONTRIBUTING.md   # MIT license · contributing guide
├── .gitignore                  # excludes models, audio, third-party repos and keys
├── docs/                       # methodology docs (start at docs/README.md), numbered 01–06
│   ├── 01-总览与路线选择.md
│   ├── 02-伴奏制作与BS-RoFormer人声分离.md
│   ├── 03-RVC音色训练与歌声转换方法论.md
│   ├── 04-RVC与GPU环境部署全流程.md
│   ├── 05-Seed-VC零样本歌声转换.md
│   ├── 06-翻唱混音与交付.md
│   └── images/banner.png       # banner (generated from real separated audio)
├── scripts/                    # runnable scripts (usage in scripts/README.md)
│   ├── separate_vocals.py      # BS-RoFormer vocal / instrumental separation
│   ├── rvc_train.sh            # one-shot RVC training (GPU machine)
│   ├── rvc_infer.py            # RVC inference
│   ├── svc_seedvc.py           # Seed-VC zero-shot singing voice conversion
│   └── remix.py                # cover mixing (dry vocal + backing → finished wav)
├── cover/                      # local audio assets (wav etc. not committed; only .gitkeep tracked)
├── output/                     # finished output folder (only .gitkeep tracked)
├── SeedVC/                     # placeholder README for third-party Seed-VC (clone / models not committed)
└── tmp/                        # local helper scripts, model cache, isolated venvs (not committed)
```

## Quick Start

**1) Vocal separation** (audio-separator 0.49.2 + BS-RoFormer; uses GPU automatically when CUDA is present, CPU is only a fallback):

```bash
# inside the environment with audio-separator installed (CPU 30 s ≈ 10 min; GPU full 4:54 song ≈ 2 min 09 s)
python scripts/separate_vocals.py cover/song.wav \
  --model "model_bs_roformer_ep_317_sdr_12.9755.ckpt" \
  --model-dir tmp/audio-separator-models \
  --out-dir cover/separated
# output: cover/separated/song-vocals.wav and cover/separated/song-instrumental.wav
```

**2) RVC training (once) → inference → mixing** (training and inference on a GPU machine, see [04](docs/04-RVC与GPU环境部署全流程.md); mixing runs anywhere):

```bash
# train (GPU machine, after conda activate rvc; ~6–10 min)
RVC_REPO=/path/to/RVC-WebUI WORK=$HOME/rvc_work LOGS_DIR=$HOME/rvc_logs \
  bash scripts/rvc_train.sh $HOME/rvc_work/dataset myvoice

# infer (GPU machine, inside the RVC repo root; all options via env vars, see 03/04)
cd $RVC_REPO
RVC_MODEL=myvoice.pth RVC_INDEX="$RVC_REPO/logs/myvoice/myvoice.index" \
RVC_IN=$HOME/rvc_work/sep/song-vocals.wav RVC_OUT=$HOME/rvc_work/rvc_out/song-rvc.wav \
python $HOME/rvc_work/scripts/rvc_infer.py

# mix (any machine with numpy / scipy / soundfile) → output/song-RVCv2-BSR分离伴奏.wav
python scripts/remix.py $HOME/rvc_work/rvc_out/song-rvc.wav \
  "BSR分离伴奏=cover/separated/song-instrumental.wav" \
  --out-dir output --song song --prefix RVCv2
```

## Docs

- [docs/README.md](docs/README.md): document index and quick task routing (Chinese).
- [01 · Overview & route selection](docs/01-总览与路线选择.md): full pipeline, route comparison, hardware timings, repo layout and compliance.
- [02 · Backing track & BS-RoFormer separation](docs/02-伴奏制作与BS-RoFormer人声分离.md): route selection, recipe, residue & instrument-damage QA, fair comparison with official backing tracks.
- [03 · RVC training & conversion methodology](docs/03-RVC音色训练与歌声转换方法论.md): data, parameters, hard requirements for inference, QA checklist and measurements.
- [04 · RVC & GPU environment setup](docs/04-RVC与GPU环境部署全流程.md): from a blank GPU machine to a finished cover, plus the pitfalls table.
- [05 · Seed-VC zero-shot conversion](docs/05-Seed-VC零样本歌声转换.md): install, parameters, measured review.
- [06 · Cover mixing & delivery](docs/06-翻唱混音与交付.md): mix chain settings, script usage, QA and delivery checklist.

## Notes

- Scripts contain no personal paths or audio; model weights (`*.pth` / `*.ckpt` / `*.index` etc.), virtualenvs, logs and large audio are excluded by [.gitignore](.gitignore).
- `SeedVC/` holds only a placeholder README in the repo; clone upstream into `tmp/SeedVC` or next to it locally (untracked), and never `git clean` the outer repo while a clone is present.
- `cover/` and `output/` keep only placeholders; local audio never goes into Git.
- Only process audio you have the right to use; do not upload songs to unknown online services and do not redistribute finished covers.

## License

[LICENSE](LICENSE) is MIT (covers this repo's docs and scripts only). Audio assets remain the property of their respective copyright holders and are kept for personal study and technical validation only.