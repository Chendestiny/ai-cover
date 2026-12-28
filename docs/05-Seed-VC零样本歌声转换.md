# 05 · Seed-VC 零样本歌声转换（SVC）

> 2026-12-26/27 实测 ｜ 上游：[Plachtaa/Seed-VC](https://github.com/Plachtaa/Seed-VC)
> 结论先行：**零样本只适合救急**。本项目实测用本人干音当参考，v1–v3 都「尖、不像」（换清唱/口播参考、降 key 都救不回来）；要像本人，走 [03 RVC 训练](03-RVC音色训练与歌声转换方法论.md)。本文保留 Seed-VC 的用法与参数，供快速试听 / 对比 / 没有训练条件时用。

## 1. 它是什么

- 零样本歌声转换（SVC）：给 1–30 秒参考音（你的干音）+ 一段原唱人声，直接转换成参考音的音色，**不需要训练**。
- 官方发布 3 个模型，歌声转换对应 **`seed-uvit-whisper-base`**（44.1 kHz，Whisper-small 内容编码器，BigVGAN 声码器，200M 参数，config `configs/presets/config_dit_mel_seed_uvit_whisper_base_f0_44k.yml`，checkpoint `DiT_seed_v2_uvit_whisper_base_f0_44k_bigvgan_pruned_ft_ema.pth`）。
- 首次推理会自动从 Hugging Face 下载 checkpoint；访问不了时在命令前加 `HF_ENDPOINT=https://hf-mirror.com`。

## 2. 仓库与安装

- 上游 clone 到 `tmp/SeedVC/`（被 gitignore；仓库里的 `SeedVC/` 只是占位说明），它自带 `.venv`、`checkpoints/`、`assets/` 等大文件，都不入库。

```bash
git clone https://github.com/Plachtaa/Seed-VC.git tmp/SeedVC
cd tmp/SeedVC
python -m venv .venv && .venv/bin/pip install -r requirements.txt   # 有 NVIDIA CUDA 时会装 CUDA 版 torch
```

## 3. 推理（命令行）

上游 `inference.py` 的歌声转换推荐参数（官方 README）：

```bash
python inference.py --source <原唱人声.wav> \
  --target <参考干音.wav> \
  --output <输出目录> \
  --diffusion-steps 30 \      # 歌声转换推荐 30–50（质量优先）；4–10 最快
  --length-adjust 1.0 \
  --inference-cfg-rate 0.7 \
  --f0-condition True \       # 歌声转换必须 True
  --auto-f0-adjust False \    # 歌声不要 True，否则会把音高拉到参考音，和伴奏不同调
  --semi-tone-shift 0 \       # 升降半音；配合自动 f0 或手动调 key
  --checkpoint <ckpt 路径，可留空自动下载> \
  --config <config 路径，可留空自动下载>
```

仓库脚本封装（参数同上，默认指向 `tmp/SeedVC`）：

```bash
python scripts/svc_seedvc.py --source cover/separated/song-vocals.wav \
  --target cover/dry/ref.wav --out-dir cover/svc_out \
  --steps 30 --cfg 0.7 --semi-tone 0
```

要点：

| 项 | 说明 |
|---|---|
| 输入 `--source` | 必须是**原唱人声**（[02](02-伴奏制作与BS-RoFormer人声分离.md) 分离出的 vocals），不是自己的清唱 |
| 参考 `--target` | 10–30 秒干净干音：无伴奏、无混响、底噪低；口播/清唱都可，但实测对「像不像」影响有限 |
| `--f0-condition` | SVC 必须 True |
| `--auto-f0-adjust` | SVC 保持 False（会改音高、跑调） |
| `--semi-tone-shift` | 输出偏高/偏低时按半音微调；实测降 2 key 也救不回「尖」 |
| `--diffusion-steps` | 30–50 质量好但慢；4–10 最快 |
| 输出 | `--output` 目录下生成带时间戳的 wav，44.1 kHz |

## 4. 实测复盘（为什么不当主线）

| 版本 | 参考干音 | 其他处理 | 听感结论 |
|---|---|---|---|
| v1 | 零样本参考 | 默认参数 | 尖、不像；「有点像掐着嗓子」 |
| v2 | 口播参考 / 清唱参考对比 | — | 都尖；换参考音没本质改善 |
| v3 | 口播参考 + 降 2 key | 官方伴奏 / 分离伴奏两版 | 仍尖；官方伴奏版比分离伴奏版好一点、但只有一点点像 |

- 「尖、娘化」的来源：**零样本本身对音色/音域的还原上限有限** + 参考干音偏沉闷 + 选曲音域偏高（如平稳的民谣向歌曲）。
- 后续试过选高低起伏更大的歌，但零样本上限没有改变；最终切换到 RVC 训练本人音色（82 s 数据即可「一半像」，补到 168 s 更好）。
- 可选的官方微调（fine-tune）：每位说话人至少 1 条语音、最少 100 步（T4 上约 2 分钟）——本项目未实测，未作为路线。

## 5. 适用场景

- 只想花几分钟试听效果、没有 GPU 训练时间、或不想先录几分钟干音。
- 需要和其它 SVC 做音质对比的基线。
- 想「像本人」→ 请改用 [03 RVC](03-RVC音色训练与歌声转换方法论.md)；转换完的干声 → [06 混音与交付](06-翻唱混音与交付.md)。

## 6. 关联

- [Plachtaa/Seed-VC](https://github.com/Plachtaa/Seed-VC)（README-ZH / EVAL）
- `scripts/svc_seedvc.py`
- 上游 `app_svc.py` / `app.py` 提供 Gradio Web UI（可选，不是本流程必需）。