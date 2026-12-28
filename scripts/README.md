# scripts/ · 可复跑脚本

> 全部为通用脚本：不含任何个人音源路径；路径都用参数/环境变量传入。方法论与实测见 [docs/](../docs/README.md)。

| 脚本 | 做什么 | 跑在哪 | 对应文档 |
|---|---|---|---|
| `separate_vocals.py` | BS-RoFormer 人声 / 伴奏分离（封装 audio-separator；自动 CUDA；处理 ASCII 临时名与输出改名） | 装了 audio-separator 的机器（GPU 优先） | [02](../docs/02-伴奏制作与BS-RoFormer人声分离.md) |
| `rvc_train.sh` | RVC 训练一键：切分 → F0/HuBERT → filelist → train → index | GPU 机器（conda 环境 `rvc`，RVC-Boss 整合包） | [03](../docs/03-RVC音色训练与歌声转换方法论.md) · [04](../docs/04-RVC与GPU环境部署全流程.md) |
| `rvc_infer.py` | RVC 推理（直接调 `VC` 类，参数全走环境变量） | GPU 机器（RVC 目录内） | [03](../docs/03-RVC音色训练与歌声转换方法论.md) · [04](../docs/04-RVC与GPU环境部署全流程.md) |
| `svc_seedvc.py` | Seed-VC 零样本歌声转换（封装上游 `inference.py`，唱歌参数已设好） | 有 Seed-VC 仓库（默认 `tmp/SeedVC`）的机器 | [05](../docs/05-Seed-VC零样本歌声转换.md) |
| `remix.py` | 翻唱混音：干声 + 一个/多个伴奏 → 成品 wav（EQ/压缩/混响/闪避/限幅） | 任意有 numpy+scipy+soundfile 的机器 | [06](../docs/06-翻唱混音与交付.md) |

## 快速示例

```bash
# 1) 人声分离（在装了 audio-separator 的环境里）
python scripts/separate_vocals.py cover/song.wav \
  --model-dir tmp/audio-separator-models --out-dir cover/separated

# 2) RVC 训练（GPU 机器；conda activate rvc 之后）
RVC_REPO=/path/to/RVC-WebUI WORK=$HOME/rvc_work LOGS_DIR=$HOME/rvc_logs \
  bash scripts/rvc_train.sh $HOME/rvc_work/dataset myvoice

# 3) RVC 推理（GPU 机器，RVC 目录内）
cd $RVC_REPO
RVC_MODEL=myvoice.pth RVC_INDEX="$PWD/logs/myvoice/added_IVF100_Flat_nprobe_4_myvoice_v2.index" \
RVC_IN=$WORK/infer/target_vocal.wav RVC_OUT=$WORK/out/vocal_rvc.wav \
python $WORK/scripts/rvc_infer.py

# 4) Seed-VC 零样本（可选）
python scripts/svc_seedvc.py --source cover/separated/song-vocals.wav \
  --target cover/dry/ref.wav --out-dir cover/svc_out --steps 30

# 5) 混音（本机）
python scripts/remix.py cover/rvc_out/vocal_rvc.wav \
  "官方伴奏=cover/song-30s-官方伴奏.wav" "BSR分离伴奏=cover/separated/song-30s-instrumental.wav" \
  --out-dir output --song song-30s --prefix RVCv1
```

## 依赖

- `separate_vocals.py`：audio-separator 0.49.2（独立 venv）+ 模型 ckpt/yaml + ffmpeg
- `rvc_train.sh` / `rvc_infer.py`：RVC-Boss 整合包（conda `rvc`、torch CUDA、预训练底模 `assets/pretrained_v2/f0G48k.pth`/`f0D48k.pth`、`assets/rmvpe`、`mute_base`）
- `svc_seedvc.py`：Seed-VC 仓库及依赖（见 05）
- `remix.py`：numpy、scipy、soundfile