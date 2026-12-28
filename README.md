<div align="center">

# ai-cover

*AI 翻唱全流程工具箱：BS-RoFormer 人声分离、RVC 音色训练与歌声转换、Seed-VC 零样本备选、翻唱混音，附可复跑脚本、实测数据与避坑清单*

[English](README.en.md) · [docs/](docs/README.md) · [scripts/](scripts/README.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![人声分离: BS-RoFormer](https://img.shields.io/badge/%E4%BA%BA%E5%A3%B0%E5%88%86%E7%A6%BB-BS--RoFormer-blue.svg)](docs/02-伴奏制作与BS-RoFormer人声分离.md)
[![CPU 30s: 9m49s](https://img.shields.io/badge/CPU%2030s-9m49s-blue.svg)](docs/02-伴奏制作与BS-RoFormer人声分离.md)
[![GPU full song: 2m09s](https://img.shields.io/badge/GPU%20full%20song-2m09s-brightgreen.svg)](docs/02-伴奏制作与BS-RoFormer人声分离.md)
[![RVC: 48k v2](https://img.shields.io/badge/RVC-48k%20v2-orange.svg)](docs/03-RVC音色训练与歌声转换方法论.md)
[![SVC: Seed-VC](https://img.shields.io/badge/SVC-Seed--VC-purple.svg)](docs/05-Seed-VC零样本歌声转换.md)

![青花瓷 30 秒原曲与 BS-RoFormer 分离出的伴奏 / 人声波形对比](docs/images/banner.png)

[当前状态](#当前状态) · [流程总览](#流程总览) · [目录地图](#目录地图) · [快速开始](#快速开始) · [文档入口](#文档入口) · [许可](#许可)

</div>

---

## 当前状态

本项目已补齐「主体」：可复跑的脚本 + 6 篇方法论文档（序号从 01 开始）+ 清晰的目录占位。

- **伴奏**：BS-RoFormer（`scripts/separate_vocals.py`）—— **30 秒纯 CPU 约 9 分 49 秒**；**整曲 294 s 在 NVIDIA GPU 上只要 2 分 09 秒**（144 切片，RTF 0.44，GPU 100% 占用约 3.2 GB 显存，比 CPU 快约 40 倍）。两轨相加与原曲残差 −77.8 dB（数学上互补，≠ 分离干净）。详见 [02](docs/02-伴奏制作与BS-RoFormer人声分离.md)。
- **音色转换**：RVC 为主路线（`scripts/rvc_train.sh` 训练 + `scripts/rvc_infer.py` 推理，48 kHz v2，10 分钟级训练、5 秒级推理）；Seed-VC 为零样本备选（`scripts/svc_seedvc.py`，实测偏尖不像，不作主线）。详见 [03](docs/03-RVC音色训练与歌声转换方法论.md)、[04](docs/04-RVC与GPU环境部署全流程.md)、[05](docs/05-Seed-VC零样本歌声转换.md)。
- **混音交付**：`scripts/remix.py` 一条命令出成品 wav（只出 wav，不导 mp3）。详见 [06](docs/06-翻唱混音与交付.md)。
- **仓库占位**：`cover/`、`output/`、`SeedVC/` 三个文件夹在仓库里各留一个占位文件（`.gitkeep` / `README.md`），音源、成品、模型权重与第三方源码只留本地，不入库。

## 流程总览

```text
原曲 wav
  └─ ① 人声分离（BS-RoFormer，GPU 优先）──► 原唱人声 vocals.wav + 伴奏 instrumental.wav
        └─ ② RVC 推理（输入=原唱人声，模型=你的音色）──► 转换后干声 vocal_rvc.wav
              └─ ③ 混音（EQ / 压缩 / 混响 / 侧链闪避 / 限幅）──► 成品 wav（只出 wav）
  可选：Seed-VC 零样本转换代替 RVC（不训练，需参考干音）
  训练（一次）：本人干音 → RVC 训练 → 音色模型 .pth + .index（只留本地）
```

## 目录地图

```text
ai-cover/
├── README.md / README.en.md    # 中 / 英说明
├── LICENSE · CONTRIBUTING.md   # MIT 许可 · 贡献指南
├── .gitignore                  # 排除模型、音源、第三方仓库与密钥
├── docs/                       # 方法论文档（索引先看 docs/README.md），编号 01–06
│   ├── 01-总览与路线选择.md
│   ├── 02-伴奏制作与BS-RoFormer人声分离.md
│   ├── 03-RVC音色训练与歌声转换方法论.md
│   ├── 04-RVC与GPU环境部署全流程.md
│   ├── 05-Seed-VC零样本歌声转换.md
│   ├── 06-翻唱混音与交付.md
│   └── images/banner.png       # 本页 banner（由实测音频波形生成）
├── scripts/                    # 可复跑脚本（用法见 scripts/README.md）
│   ├── separate_vocals.py      # BS-RoFormer 人声 / 伴奏分离
│   ├── rvc_train.sh            # RVC 训练一键（GPU 机器）
│   ├── rvc_infer.py            # RVC 推理
│   ├── svc_seedvc.py           # Seed-VC 零样本歌声转换
│   └── remix.py                # 翻唱混音（干声 + 伴奏 → 成品 wav）
├── cover/                      # 本地音源 / 伴奏 / 分离产物（*.wav 等不入库，仅 .gitkeep 占位）
├── output/                     # 成品目录（仅 .gitkeep 占位）
├── SeedVC/                     # 第三方 Seed-VC 占位说明（上游 clone / 模型不入库）
└── tmp/                        # 本机临时脚本、模型缓存、独立虚拟环境（不入库）
```

## 快速开始

**1）人声分离**（audio-separator 0.49.2 + BS-RoFormer；有 CUDA 的机器自动走 GPU，纯 CPU 只做兜底）：

```bash
# 在装了 audio-separator 的环境里（CPU 30 s ≈ 10 分钟；GPU 整曲 4:54 ≈ 2 分 09 秒）
python scripts/separate_vocals.py cover/song.wav \
  --model "model_bs_roformer_ep_317_sdr_12.9755.ckpt" \
  --model-dir tmp/audio-separator-models \
  --out-dir cover/separated
# 输出：cover/separated/song-vocals.wav 与 cover/separated/song-instrumental.wav
```

**2）RVC 训练（一次性）→ 推理 → 混音**（训练与推理在 GPU 机器上，见 [04](docs/04-RVC与GPU环境部署全流程.md)；混音任意机器可跑）：

```bash
# 训练（GPU 机器，conda activate rvc 后；约 6–10 分钟）
RVC_REPO=/path/to/RVC-WebUI WORK=$HOME/rvc_work LOGS_DIR=$HOME/rvc_logs \
  bash scripts/rvc_train.sh $HOME/rvc_work/dataset myvoice

# 推理（GPU 机器，RVC 根目录内；参数全走环境变量，详见 03/04）
cd $RVC_REPO
RVC_MODEL=myvoice.pth RVC_INDEX="$RVC_REPO/logs/myvoice/myvoice.index" \
RVC_IN=$HOME/rvc_work/sep/song-vocals.wav RVC_OUT=$HOME/rvc_work/rvc_out/song-rvc.wav \
python $HOME/rvc_work/scripts/rvc_infer.py

# 混音（任意机器，需 numpy / scipy / soundfile）→ output/song-RVCv2-BSR分离伴奏.wav
python scripts/remix.py $HOME/rvc_work/rvc_out/song-rvc.wav \
  "BSR分离伴奏=cover/separated/song-instrumental.wav" \
  --out-dir output --song song --prefix RVCv2
```

## 文档入口

- [docs/README.md](docs/README.md)：文档索引与任务入口速查。
- [01 · 总览与路线选择](docs/01-总览与路线选择.md)：全链路、路线对比、硬件耗时、仓库结构与合规。
- [02 · 伴奏制作与 BS-RoFormer 人声分离](docs/02-伴奏制作与BS-RoFormer人声分离.md)：路线选择、实操、残留与损伤验收、与官方伴奏公平对比。
- [03 · RVC 音色训练与歌声转换方法论](docs/03-RVC音色训练与歌声转换方法论.md)：素材、参数、推理硬性要求、验收清单与实测。
- [04 · RVC 与 GPU 环境部署全流程](docs/04-RVC与GPU环境部署全流程.md)：从空 GPU 机器装环境到出成品，附踩坑总表。
- [05 · Seed-VC 零样本歌声转换](docs/05-Seed-VC零样本歌声转换.md)：安装、参数、实测复盘。
- [06 · 翻唱混音与交付](docs/06-翻唱混音与交付.md)：混音链参数、脚本用法、验收与交付清单。

## 环境与注意事项

- 脚本不含任何个人路径与音源；模型权重（`*.pth` / `*.ckpt` / `*.index` 等）、虚拟环境、日志、大体积音频均由 [.gitignore](.gitignore) 排除。
- `SeedVC/` 在仓库里只有占位说明；上游 clone 请放 `tmp/SeedVC` 或本目录本地（不入库），不要在已有 clone 时对仓库做 `git clean`。
- `cover/` 与 `output/` 只保留占位文件；本地音频永远不进 Git。
- 仅处理自己有权使用的素材；不把歌曲上传到不明在线服务，不公开分发成品。

## 许可

[LICENSE](LICENSE) 为 MIT（仅覆盖本仓库文档与脚本）。音频素材版权归原作者 / 版权方所有，仅作个人学习与技术验证，不公开分发成品。