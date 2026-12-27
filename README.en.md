<div align="center">

# ai-cover

*AI cover-song & backing-track methodology: local vocal separation, official-backing comparison and QA, cover mixing — with real measurements and pitfalls*

[中文](README.md) · [docs/](docs/README.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![Vocal separation: BS-RoFormer](https://img.shields.io/badge/vocal%20separation-BS--RoFormer-blue.svg)](docs/08-伴奏制作方法论.md)
[![CPU 30s: 9m49s](https://img.shields.io/badge/CPU%2030s-9m49s-blue.svg)](docs/08-伴奏制作方法论.md)
[![GPU full song: 2m09s](https://img.shields.io/badge/GPU%20full%20song-2m09s-brightgreen.svg)](docs/08-伴奏制作方法论.md)

![Waveforms of a 30-second original mix vs BS-RoFormer separated backing and vocals](docs/images/banner.png)

[Status](#status) · [Layout](#layout) · [Quick Start](#quick-start) · [Docs](#docs) · [License](#license)

</div>

---

## Status

- [08 · Backing-track methodology](docs/08-伴奏制作方法论.md) (Chinese) covers route selection and real BS-RoFormer separation runs: **30 s on pure CPU takes ≈ 9 min 49 s**, while **a full 294 s song takes only 2 min 09 s on an NVIDIA GPU** (144 chunks, RTF 0.44, 100% GPU utilisation, ~3.2 GB VRAM — about 40× faster than CPU). Summing both stems reproduces the original mix to −77.8 dB residual (mathematically complementary, **not** a proof of clean separation).
- Experiment audio and notes (30 s trial + full-song run) stay in local `cover/` (the whole `cover/` folder is local-only, not committed); the `output/` folder is kept in the repo as an empty placeholder.
- **Recommended flow**: separate the full song once on a machine with an NVIDIA CUDA GPU (local card or cloud GPU) → cut the 30 s trial clip from the full-song stems (corr 0.9996+ vs a direct 30 s run, equivalent); pure CPU is only a fallback.

## Layout

```text
ai-cover/
├── README.md / README.en.md    # Chinese / English docs
├── LICENSE · CONTRIBUTING.md   # MIT license · contributing guide
├── docs/                       # methodology & doc index (start at docs/README.md)
│   ├── 08-伴奏制作方法论.md    # route selection + BS-RoFormer recipe + QA
│   └── images/banner.png       # banner (generated from real separated audio)
├── cover/                      # local audio assets (source, backing, stems; not committed)
├── output/                     # output folder (empty placeholder via .gitkeep)
├── SeedVC/                     # third-party Seed-VC repo (not committed)
└── tmp/                        # local venv, model cache and helper scripts (not committed)
```

## Quick Start

Re-run vocal separation (audio-separator 0.49.2 + BS-RoFormer).

**CPU (fallback; ≈ 10 min for 30 s):**

```powershell
audio-separator.exe "cover\青花瓷-30s-原曲.wav" `
  --model_filename model_bs_roformer_ep_317_sdr_12.9755.ckpt `
  --model_file_dir "tmp\audio-separator-models" `
  --output_dir "cover\人声分离-30s" `
  --output_format WAV --log_level info
```

**GPU (recommended; a 4:54 song in ≈ 2 min 09 s)**: on any NVIDIA CUDA GPU (local or cloud), install `audio-separator` into an isolated venv (`python -m venv --system-site-packages && pip install audio-separator==0.49.2`, ~8–9 min) and copy the model ckpt + yaml into `as_models/`; the CLI has no `--device` flag — torch picks CUDA automatically:

```bash
~/as_venv/bin/audio-separator ~/rvc_work/song_full.wav \
  --model_filename model_bs_roformer_ep_317_sdr_12.9755.ckpt \
  --model_file_dir ~/as_models \
  --output_dir ~/rvc_work/sep_out \
  --output_format WAV --log_level info
```

## Docs

- [docs/README.md](docs/README.md): document index and task entry points (Chinese).
- [08 · Backing-track methodology](docs/08-伴奏制作方法论.md) (Chinese): route selection, the audio-separator recipe, vocal-residue & instrument-damage QA, and fair comparison against the official backing track.
- Separation notes (local `cover/人声分离-30s/分离记录.md`, not committed; Chinese): model, command, timing, levels, listening conclusions and the GPU full-song run.

## Notes

- `SeedVC/` is its own git repo (local CPU patch, models, venv); do not commit it from the outer repo and never `git clean` it.
- `SeedVC/`, `tmp/`, `cover/`, model weights, virtualenvs and logs are excluded by [.gitignore](.gitignore).
- Only process audio you have the right to use; do not upload songs to unknown online services and do not redistribute finished covers.

## License

[LICENSE](LICENSE) is MIT (covers this repo's docs and scripts only). Audio assets remain the property of their respective copyright holders and are kept for personal study and technical validation only.