# 03 · RVC 音色训练与歌声转换方法论

> 2026-12-27 / 28 ｜ 前置：[02 人声分离](02-伴奏制作与BS-RoFormer人声分离.md)｜部署命令：[04 GPU 环境部署](04-RVC与GPU环境部署全流程.md)｜混音：[06 混音与交付](06-翻唱混音与交付.md)
> 本文只讲**方法**：做什么、按什么顺序、怎么调、怎么验收。命令封装在 `scripts/rvc_train.sh`、`scripts/rvc_infer.py`。

## 1. 路线定位：为什么是 RVC

| 路线 | 要不要训练 | 上限 | 结论 |
|---|---|---|---|
| Seed-VC 零样本 | 不用，给参考音即可 | 低：实测「尖、不像」 | 只当救急（见 [05](05-Seed-VC零样本歌声转换.md)） |
| **RVC 训练本人音色** | 要，5–10 分钟干音 | 「像不像」取决于数据量与音域覆盖 | **主线** |

RVC 做的是**音色替换**，不碰旋律 / 节奏 / 歌词 / 咬字。所以：

- 推理输入 = **原唱人声**（在调、节奏对），通常来自 [02](02-伴奏制作与BS-RoFormer人声分离.md) 的 `*人声*.wav`；
- 本人清唱 / 口播 = **训练素材**（只学音色，跑调、错词、节奏乱都不影响）；
- **一个音色模型只训一次，以后换歌只跑推理**——不用每首歌都自己唱一遍。只有想「更像 / 补足音域」时才补数据重训。

## 2. 素材准备（决定上限）

| 要求 | 说明 |
|---|---|
| 内容 | 纯人声：清唱、口播、朗读都可；无伴奏、无 BGM、无混响、底噪低 |
| 时长 | 官方建议 ≥10 分钟；5 分钟可用；**82 秒（33 s + 35 s + 14 s 三段）实测 = 「一半像」**；补到 **168 秒**（3 条）重训后可用 |
| 去重 | 互相重叠的片段只留一条（如 14 s 清唱参考是 33 s 片段的子集 → 不用） |
| 覆盖 | 尽量多音高 / 多情绪（低音、高音、轻声、真声），RVC 会把音域外的音「掐」 |
| 清洗 | 裁静音、去削波、70 Hz 高通、轻微提亮（+3 dB @ 2 kHz），48 kHz 单声道 16-bit、峰值 ≤ −3 dBFS |
| 命名 | 上传前复制成 ASCII 名（`dry1.wav` …），中文名 scp 容易出编码问题 |
| 格式 | 任意采样率/声道，预处理统一到 48k |

## 3. 流程总览（一趟 ≈ 10–15 分钟，RTX 3080 Ti 12GB）

| 步 | 做什么 | 命令（GPU 机器内） | 耗时 / 产物 |
|---|---|---|---|
| 0 | 环境 | `conda activate rvc; cd $RVC_REPO; export PYTHONPATH=$PWD`；`mkdir -p $LOGS_DIR $WORK/{dataset,infer,out,scripts}`；`cp -rn mute_base/. $LOGS_DIR/mute/`；GPU 分离环境见 04 §5-B | 一次性（每台机器 / 重装） |
| 0.5 | **人声 / 伴奏分离（GPU）** | `audio-separator` + BS-RoFormer（见 02 / 04），自动走 CUDA | 整曲 4:54 → **2 分 09 秒** → 人声 + 伴奏两轨；**30 s 试音片段从整曲产物截** |
| 1 | 切分 | `python train/preprocess.py <dataset> 48000 4 logs/<exp> False 3.7`（先 `cp configs/v2/48k.json logs/<exp>/config.json`） | 秒级；`0_gt_wavs/*.wav` |
| 2 | F0 + HuBERT | `extract_f0.py cuda 1 0 0 logs/<exp> True`；`extract_hubert_feature.py cuda 1 0 0 logs/<exp> v2 True` | 秒级；`2a_f0` `2b-f0nsf` `3_feature768` |
| 3 | filelist + 训练 | 写 `logs/<exp>/filelist.txt`（每片一行 + 2 行 mute）；`train.py -e <exp> -sr 48k -f0 1 -bs 8 -g 0 -te 200 -se 50 -pg f0G48k.pth -pd f0D48k.pth -l 1 -c 0 -sw 1 -v v2` | 200 轮 ≈ 6.3–10 分钟（1.9–2.9 s/轮） |
| 4 | 索引 | `train_index.py <exp> v2 assets/indices $(nproc)` | 秒级；`added_IVF*_Flat_nprobe_4_<exp>_v2.index` |
| 5 | 推理 | `scripts/rvc_infer.py`（调 `VC` 类，见 §5） | 30 s 音频 ≈ 4.5 s → 48k 干声 |
| 6 | 混音 | `scripts/remix.py <干声> "伴奏名=伴奏路径"` | 秒级 → wav（只出一份，不导 mp3） |
| 7 | 归档 | `.pth` + `.index` + `config.json` 存到 `cover/rvc_models/<角色>-vN/`；分离产物 → `cover/separated/`；干声 → `cover/rvc_out/`；成品 → `output/`；云 GPU 控制台关机 | 关机即停计费 |

封装脚本（在 GPU 机器上）：

```bash
# 一键训练（切分 → F0/HuBERT → filelist → 训练 → 索引）
RVC_REPO=/path/to/Retrieval-based-Voice-Conversion-WebUI WORK=$HOME/rvc_work \
  bash scripts/rvc_train.sh $HOME/rvc_work/dataset myvoice

# 推理（参数全走环境变量，脚本本身不能带命令行参数，见 §5）
cd $RVC_REPO
RVC_MODEL=myvoice.pth RVC_INDEX="$PWD/logs/myvoice/added_IVF100_Flat_nprobe_4_myvoice_v2.index" \
RVC_IN=$WORK/infer/target_vocal.wav RVC_OUT=$WORK/out/vocal_rvc.wav \
python $WORK/scripts/rvc_infer.py
```

> **云 GPU 按量计费时的顺序**：机器开着就让 GPU 干活，别让 GPU 0% 空转、本机 CPU 慢等——**先 GPU 分离（整曲 2 分钟）→ 再训练 → 再推理**；分离期间别并行训练/推理（会互相拖慢）。

## 4. 参数怎么看、怎么调

### 训练（`train.py`）

| 参数 | 推荐值 | 说明 |
|---|---|---|
| `-v` / `-sr` | `v2` / `48k` | 48k 更细；32k 更省显存；v2 只有 32k/48k 两档 |
| `-te` | 200 | 总轮数；数据少 200 够了，数据多可 300–500 |
| `-se` | 50 | 每 50 轮存一份中间权重（`<exp>_e50_s300.pth` …），方便换着听 |
| `-bs` | 8 | 批大小；10 分钟数据可降到 4 |
| `-f0 1` / `-pg` `-pd` | 1 / `f0G48k.pth` `f0D48k.pth` | 开音高、用带 F0 的预训练底模 |
| `-l 1` `-c 0` `-sw 1` | — | 只留最新 checkpoint / 不缓存进显存 / 每次存档另存小模型 |
| `RVC_CUDA_GRAPH=0` | 环境变量 | 后台跑稳一点 |

### 推理（`vc_single`）

| 参数 | 推荐 | 作用 / 调法 |
|---|---|---|
| `f0_up_key` | 0 | 升降调半音；0 = 跟原唱同调。原唱人声如果已经调过，就别再动 |
| `f0_method` | `rmvpe` | 音高提取，默认最好 |
| `index_rate` | 0.75 | 检索特征占比：更「像」→ 0.85；发音更稳/更清 → 0.5–0.6 |
| `protect` | 0.33 | 清音/辅音保护：齿音、气声糊/哑 → 调高 0.4–0.5（太高会发闷） |
| `rms_mix_rate` | 0.25 | 音量包络混合，原唱动态越大越别调高 |
| `resample_sr` | 0 | 0 = 沿用模型 48000 |

## 5. 推理脚本的硬性要求（踩过的坑，别省）

1. import 前设好 4 个环境变量：`weight_root=assets/weights`、`index_root=logs`、`outside_index_root=assets/indices`、**`rmvpe_root=assets/rmvpe`**（漏最后一个 → `KeyError: 'rmvpe_root'`）。
2. `Config()` 会 `argparse.parse_args()` → **推理脚本不能带自己的命令行参数**，参数用环境变量传（`RVC_MODEL/RVC_INDEX/RVC_IN/RVC_OUT/RVC_F0UP/RVC_INDEX_RATE/RVC_RMS/RVC_PROTECT`）。
3. `cd` 到 RVC 目录再 import（全部相对路径）。
4. 不要开 Gradio；`bash start_webui.sh` 只是备选（默认端口 7865；云上要按平台映射端口传，如 `start_webui.sh 6006`）。
5. `file_index` 传 `logs/<exp>/added_...index` 绝对/相对路径均可（框架会把 `trained` 自动换成 `added`）。
6. **`get_vc` 的返回值随 fork 而异**：新版 fork 传 protect 参数会返回 5 元组（`ValueError: too many values to unpack (expected 3)` 就是它）→ 只传 sid：`vc.get_vc(model)`（新旧版都返回状态 dict）；`vc_single` 都是 `(status, (sr, audio))`。
7. **`vc_single` 返回的 audio 可能是 int16 量级**（实测峰值 ~20000）：直接 `sf.write(..., subtype='PCM_16')` 会把 float 削波成满刻度噪声（RMS 0.0 dBFS / peak 0.0）→ 写盘前判 `abs(audio).max() > 1.5` 就 `/32768.0`。写完后**必查**干声的 RMS/peak：正常应在 −20 ~ −15 dBFS / ≤ −3 dBFS 一类量级，出现 0.0 dBFS 就是被削波了。
8. 人声分离优先放 **GPU**（见 04 §5-B）；只能本机 Windows CPU 跑 audio-separator 时注意中文名临时目录问题（02 §3.5）。

`scripts/rvc_infer.py` 已处理 1/2/6/7 四条。

## 6. 验收清单（听 + 看）

- [ ] 分离产物两轨齐全、电平和原曲对得上（02 §3.3）
- [ ] 训练日志出现「训练已完成，正在保存最终模型」；`assets/weights/<exp>*.pth` 与 `logs/<exp>/*.index` 都在
- [ ] 推理干声 48k、时长对、RMS 约 −20 dBFS、峰值 ≤ −3 dBFS（不是 0.0 dBFS）
- [ ] 与伴奏混音后：人声不被伴奏压住、峰值 ≤ −1 dBFS、无削波、时长与伴奏一致
- [ ] 两个伴奏版本（官方 / 分离）都听一遍；记录「像 / 尖 / 音量」一句话结论
- [ ] 模型权重、索引、config 已备份；云 GPU 已关机

## 7. 实测记录（匿名）

| 项 | v1 | v2 |
|---|---|---|
| 训练数据 | 清唱 33.30 s + 清唱 34.96 s + 口播 14.00 s ≈ 82 s → 24 切片 | 清洗干音 3 条 ≈ 168 s → 44 切片 |
| 训练 | v2 48k，bs 8，200 轮，≈1.9 s/轮 → ≈6.3 分钟 | v2 48k，bs 8，200 轮，≈2.9 s/轮 → ≈10 分钟 |
| 推理输入 | 30 s 原唱人声（BS-RoFormer，44.1k） | 30 s 原唱人声（BS-RoFormer） |
| 推理参数 | f0up 0 / rmvpe / index_rate 0.75 / rms 0.25 / protect 0.33；30 s ≈ 4.5 s | 同左；30 s ≈ 4.7 s；输出 48k、29.98 s、RMS −20.3 dBFS、peak −3.7 dBFS |
| 混音 | 官方伴奏版 / BSR 分离伴奏版各一份 | BSR 分离伴奏（该曲无官方伴奏）→ RMS −12.2 dBFS、peak −1.0 dBFS |
| 听感 | 官方伴奏版「一半像，不尖」；BSR 版「有点尖、不像」 | 待试听 |

### 已知的失败 / 教训

- **零样本（Seed-VC）**：声音尖、不像，换参考音（清唱/口播）或降 key 都救不回来 → 不作为主线。
- **「掐着嗓子 / 娘化」的观感**来自两端：素材太少（82 s）+ 音域没覆盖 → 提亮 EQ 过猛会更明显。
- 干掉「尖」的两个有效手段：**换官方伴奏**、**降 EQ 提亮幅度**。
- 拿本人清唱当推理输入是错的：RVC 不改旋律，跑调会原样保留。

## 8. 下一步（想更「像」时按顺序做）

1. **补干音到 5–10 分钟**（安静环境、自然音量、覆盖高低音与轻声；不用重唱同一首，随便读/唱别的也行），重训同一套流程。
2. 换中间权重（`<exp>_e50/e100/e150/e200.pth`）逐一听，挑最像的。
3. 微调推理参数：`index_rate` 0.6–0.85、`protect` 0.33–0.5。
4. 再换歌试：选有起伏的歌，不要太平的念唱。

## 9. 关联

- [04 · RVC 与 GPU 环境部署全流程](04-RVC与GPU环境部署全流程.md)（从零装环境、完整命令、踩坑表）
- [05 · Seed-VC 零样本歌声转换](05-Seed-VC零样本歌声转换.md)
- [06 · 翻唱混音与交付](06-翻唱混音与交付.md)
- `scripts/rvc_train.sh` · `scripts/rvc_infer.py`