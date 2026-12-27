<div align="center">

# ai-cover

*AI 翻唱与伴奏制作方法论：本地人声分离、官方伴奏对比验收、翻唱混音，附实测数据与避坑清单*

[English](README.en.md) · [docs/](docs/README.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![人声分离: BS-RoFormer](https://img.shields.io/badge/%E4%BA%BA%E5%A3%B0%E5%88%86%E7%A6%BB-BS--RoFormer-blue.svg)](docs/08-伴奏制作方法论.md)
[![CPU 30s: 9m49s](https://img.shields.io/badge/CPU%2030s-9m49s-blue.svg)](docs/08-伴奏制作方法论.md)
[![GPU full song: 2m09s](https://img.shields.io/badge/GPU%20full%20song-2m09s-brightgreen.svg)](docs/08-伴奏制作方法论.md)

![青花瓷 30 秒原曲与 BS-RoFormer 分离出的伴奏 / 人声波形对比](docs/images/banner.png)

[当前状态](#当前状态) · [目录地图](#目录地图) · [快速开始](#快速开始) · [文档入口](#文档入口) · [许可](#许可)

</div>

---

## 当前状态

- [08 · 伴奏制作方法论](docs/08-伴奏制作方法论.md) 记录伴奏路线选择与 BS-RoFormer 原曲人声分离实测：**30 秒纯 CPU 约 9 分 49 秒**；**整曲 294 s 在 NVIDIA GPU 上只要 2 分 09 秒**（144 切片，RTF 0.44，GPU 100% 占用约 3.2 GB 显存，比 CPU 快约 40 倍）。两轨相加与原曲残差 −77.8 dB（数学上互补，≠ 分离干净）。
- 30 秒实验与整曲分离的音频及记录在本地 `cover/`（整个 `cover/` 只留本地，不入库）；`output/` 成品目录保留在仓库里（空目录占位）。
- **推荐流程**：整曲在有 NVIDIA CUDA 显卡（本地卡或云 GPU）的机器上一次分离 → 30 s 试音片段从整曲产物截（与单独 30 s 分离 corr 0.9996+，等价）；纯 CPU 只做兜底。

## 目录地图

```text
ai-cover/
├── README.md / README.en.md    # 中 / 英说明
├── LICENSE · CONTRIBUTING.md   # MIT 许可 · 贡献指南
├── docs/                       # 方法论与文档索引（先看 docs/README.md）
│   ├── 08-伴奏制作方法论.md    # 路线选择 + BS-RoFormer 实操 + 验收
│   └── images/banner.png       # 本页 banner（由实测音频波形生成）
├── cover/                      # 本地音频素材（原曲、伴奏、分离产物；整体不入库）
├── output/                     # 成品输出目录（空目录占位，.gitkeep）
├── SeedVC/                     # 第三方 Seed-VC 仓库（不入库）
└── tmp/                        # 独立虚拟环境、模型缓存与本地脚本（不入库）
```

## 快速开始

复跑 30 秒原曲的人声分离（audio-separator 0.49.2 + BS-RoFormer）。

**CPU（兜底；30 s 约 10 分钟）：**

```powershell
audio-separator.exe "cover\青花瓷-30s-原曲.wav" `
  --model_filename model_bs_roformer_ep_317_sdr_12.9755.ckpt `
  --model_file_dir "tmp\audio-separator-models" `
  --output_dir "cover\人声分离-30s" `
  --output_format WAV --log_level info
```

**GPU（推荐；整曲 4:54 约 2 分 09 秒）**：任意 NVIDIA CUDA 卡（本地或云 GPU）上，把 `audio-separator` 装在独立 venv（`python -m venv --system-site-packages && pip install audio-separator==0.49.2`，约 8–9 分钟），模型 ckpt + yaml 拷到 `as_models/`；CLI 无 `--device`，torch 见到 CUDA 自动走 GPU：

```bash
~/as_venv/bin/audio-separator ~/rvc_work/song_full.wav \
  --model_filename model_bs_roformer_ep_317_sdr_12.9755.ckpt \
  --model_file_dir ~/as_models \
  --output_dir ~/rvc_work/sep_out \
  --output_format WAV --log_level info
```

## 文档入口

- [docs/README.md](docs/README.md)：本项目的文档索引与任务入口。
- [08 · 伴奏制作方法论](docs/08-伴奏制作方法论.md)：伴奏路线选择、BS-RoFormer 实操、残留与损伤验收、与官方伴奏公平对比。
- 分离记录（本地 `cover/人声分离-30s/分离记录.md`，不入库）：模型、命令、耗时、电平、试听结论与 GPU 整曲实测。

## 环境与注意事项

- `SeedVC/` 是独立 git 仓库，含本地 CPU 补丁、模型与虚拟环境；不要在外层仓库直接提交或 `git clean` 它。
- `SeedVC/`、`tmp/`、`cover/`、模型权重、虚拟环境与日志由 [.gitignore](.gitignore) 排除。
- 仅处理自己有权使用的素材；不把歌曲上传到不明在线服务，不公开分发成品。

## 许可

[LICENSE](LICENSE) 为 MIT（仅覆盖本仓库文档与脚本）。音频素材版权归原作者 / 版权方所有，仅作个人学习与技术验证，不公开分发成品。