# 04 · RVC 与 GPU 环境部署全流程（训练/推理 + GPU 人声分离）

> 2026-12-27/28 实测 ｜ 方法论见 [03](03-RVC音色训练与歌声转换方法论.md)｜人声分离见 [02](02-伴奏制作与BS-RoFormer人声分离.md)
> 本文 = 从零把 RVC 装到一台 **NVIDIA CUDA** 机器并跑通 人声分离 → 训练 → 推理 → 下载 → 混音 的通用步骤 + 踩坑表。**只要求 NVIDIA CUDA 显卡，跟平台无关**：本地 NVIDIA 卡或任意一家云 GPU 命令完全一样。
> 铁律：云 GPU 按量计费，**机器开着就让 GPU 干活**——人声分离、训练、推理都在这块卡上跑（§5-B / §5 / §6），别让 GPU 0% 空转、本机 CPU 慢等十几分钟。

## 0. 全景（先看这张表）

| 阶段 | 在哪做 | 做什么 | 耗时（实测，RTX 3080 Ti 12GB） |
|---|---|---|---|
| ① 拿到 GPU 机器 | 本地 / 云控制台 | 本地：NVIDIA CUDA 显卡机器 + conda；云：按量租一块带 RVC 整合包环境的 NVIDIA 卡实例 | 1–3 分钟（云上拉镜像） |
| ② 登录 | 本机终端 | 本地直接开；远程 `ssh -p <端口> <user>@<host>`（端口/域名每次开机可能变） | 秒级 |
| ③ 首次准备 | GPU 机器内 | 激活 conda `rvc`、建 `$WORK` / `$LOGS_DIR`、拷 `mute_base` 到 `logs/mute` | 秒级（每台机器/每次重装一次） |
| ④ 传素材 | 本机 → 机器 | 本地直接 cp；远程 `scp`。干音（训练）+ 原曲（分离）+ 原唱人声/伴奏（推理），中文名先改 ASCII | 秒级 |
| ④-B | **GPU 人声分离** | GPU 机器内 | `audio-separator`（独立 venv + BS-RoFormer，自动走 CUDA）把原曲拆成 人声 + 伴奏 | 整曲 4:54 → **2 分 09 秒**（GPU 100%，~3.2 GB 显存）；本机 CPU 30 s 就要 12–13 分钟 |
| ⑤ 训练 | GPU 机器内 | 切分 → F0/HuBERT → filelist → `train.py` → `train_index.py` | 82 s 数据 24 片 200 轮 ≈ 6.3 分钟；168 s 数据 44 片 ≈ 10 分钟 |
| ⑥ 推理 | GPU 机器内 | Python 调 `VC` 类（`scripts/rvc_infer.py`，别开 WebUI） | 30 s 音频 ≈ 4.5–4.7 秒 |
| ⑦ 下载 + 混音 | 本机 | 拷/`scp` 回 `.pth/.index/config.json`、分离产物、干声；本机 `scripts/remix.py` | 秒级 |
| ⑧ 收尾 | — | 云 GPU：控制台**关机**停计费；长时间关机实例可能被释放（数据清空），先下载 | — |

> 一趟完整跑（从开机到关机）实测不到半小时；一个音色模型只训一次，以后换歌只做 ③（换机器/重装时）+ ④ + ④-B + ⑥⑦。
> 显存 **12GB 用不完**（训练峰值远低于 12GB；GPU 人声分离约 3.2 GB）；≥8GB 的 NVIDIA 卡都能跑，10 分钟的大数据集把 `-bs` 降到 4 即可。

## 1. 硬件与环境要求

| 项 | 要求 / 说明 |
|---|---|
| 显卡 | **NVIDIA CUDA 显卡**（实测 RTX 3080 Ti 12GB；≥8GB 显存稳妥）。**AMD 显卡不行**（无 CUDA）。 |
| 系统 / 驱动 | Linux 或 Windows + 已装 NVIDIA 驱动（`nvidia-smi` 能看到卡与 CUDA 版本） |
| Python 环境 | conda 环境 `rvc`（实测：Python 3.12，torch CUDA 12.8 / PyTorch 2.7.1）——现成整合包/镜像自带 |
| RVC 代码 | RVC-Boss **RVC-WebUI-20260723** 整合包（目录名 `Retrieval-based-Voice-Conversion-WebUI20260723`，自带 `assets/pretrained_v2/f0G48k.pth` `f0D48k.pth`、`assets/rmvpe`、`mute_base/`） |
| 装环境两条路 | ① 用现成整合包 / 带 RVC 的镜像（实测走这条，最省事，推荐）；② 从源码 clone 后按 RVC 官方 README 装依赖（**未实测**） |
| 路径占位符 | `RVC_REPO` = RVC 根目录；`WORK` = 数据/素材/输出目录（`dataset/` `infer/` `out/` `scripts/`，放数据盘/大目录）；`LOGS_DIR` = 训练日志目录（仓库里的 `logs` 若是软链就指向它；不是软链就用 `$RVC_REPO/logs`） |

> 换平台/换机器只需改 3 个路径：`RVC_REPO`、`WORK`、`LOGS_DIR`。

## 2. 登录并确认环境

- 本地 NVIDIA 机器：开终端 → `nvidia-smi` 看到卡 → `conda activate rvc` → `cd $RVC_REPO`。
- 云 GPU：从控制台拿到 `ssh -p <端口> <user>@<host>`；免密用 `~/.ssh/config` 指定 `IdentityFile` → `ssh -p <端口> -o BatchMode=yes <user>@<host> "echo OK"`。
- 确认：`ls $RVC_REPO/configs/v2/48k.json`、`ls $RVC_REPO/assets/pretrained_v2/`、`ls -l $RVC_REPO/logs`（看是不是软链、指向哪）。

## 3. 首次准备（每台机器 / 每次重装一次）

```bash
source /root/miniconda3/etc/profile.d/conda.sh && conda activate rvc   # 换成你的 conda 路径
export RVC_REPO=/root/Retrieval-based-Voice-Conversion-WebUI20260723   # ← 你的 RVC 根目录
export WORK=$HOME/rvc_work                                            # ← 数据/素材目录（放数据盘/大目录）
export LOGS_DIR=$HOME/rvc_logs                                        # ← logs 软链目标（`ls -l logs` 看）
cd $RVC_REPO && export PYTHONPATH=$PWD

ls -l logs                                             # 软链？→ LOGS_DIR 就是它的目标；不是软链 → LOGS_DIR=$RVC_REPO 也行
mkdir -p $LOGS_DIR $WORK/{dataset,infer,out,scripts}
cp -rn mute_base/. $LOGS_DIR/mute/                     # mute 是训练 filelist 里必须的 2 个样本
ls $LOGS_DIR/mute/0_gt_wavs/                           # 应有 mute48k.wav
```

> 注意：若 `logs` 是软链而目标目录不存在，`cp` 会失败——先 `mkdir -p $LOGS_DIR`。
> 云主机系统盘往往很小（30GB 级），把 `WORK`、`LOGS_DIR` 放到数据盘（挂载点看 `df -h`）。

可选：网页 UI `bash start_webui.sh`（默认 7865；云平台若只映射固定端口要传端口号，如 `bash start_webui.sh 6006`）——本流程**不需要**。

## 4. 传素材

```powershell
# 本地机器：直接 cp
# 远程：中文文件名先复制成 ASCII 名（scp 中文名易出编码问题）
scp -P <端口> -o BatchMode=yes "stage\dry1.wav" "stage\dry2.wav" "stage\dry_speech.wav" <user>@<host>:$WORK/dataset/
scp -P <端口> -o BatchMode=yes "stage\target_vocal.wav" "stage\acc_official.wav" "stage\acc_bsr.wav" <user>@<host>:$WORK/infer/
```

## 5. 五步训练（GPU 机器内，全部命令行，不用开 WebUI）

```bash
# 公共前置（每个新 ssh 会话都要重新跑）
source /root/miniconda3/etc/profile.d/conda.sh && conda activate rvc
cd $RVC_REPO && export PYTHONPATH=$PWD
EXP=myvoice               # EXP = 模型名（ASCII），每次训练一个名字
```

### 5.1 切分（preprocess）

```bash
mkdir -p logs/$EXP && cp configs/v2/48k.json logs/$EXP/config.json   # 必须：train.py 从 logs/$EXP/config.json 读 hparams
python train/preprocess.py $WORK/dataset 48000 4 "$PWD/logs/$EXP" False 3.7
ls logs/$EXP/0_gt_wavs/*.wav | wc -l
```

参数顺序：`inp_root sr n_p exp_dir noparallel per`（per = 每片目标秒数 3.7）。

### 5.2 F0（rmvpe，GPU）+ HuBERT 特征

```bash
python train/dataset/extract_f0.py cuda 1 0 0 "$PWD/logs/$EXP" True
python train/dataset/extract_hubert_feature.py cuda 1 0 0 "$PWD/logs/$EXP" v2 True
# 三个目录数量都应 = 切片数
for d in 2a_f0 2b-f0nsf 3_feature768; do echo $d $(ls logs/$EXP/$d | wc -l); done
```

`extract_f0.py <device> <n_part> <i_part> <gpu> <exp_dir> <is_half>`；`extract_hubert_feature.py <device> <n_part> <i_part> <gpu> <exp_dir> <version> <is_half>`（v2 → `3_feature768`）。

### 5.3 写 filelist.txt + 训练（后台）

```bash
EXP_DIR=$PWD/logs/$EXP; REPO=$PWD
> $EXP_DIR/filelist.txt
for f in $EXP_DIR/0_gt_wavs/*.wav; do n=$(basename "$f" .wav); echo "$EXP_DIR/0_gt_wavs/$n.wav|$EXP_DIR/3_feature768/$n.npy|$EXP_DIR/2a_f0/$n.wav.npy|$EXP_DIR/2b-f0nsf/$n.wav.npy|0" >> $EXP_DIR/filelist.txt; done
for i in 1 2; do echo "$REPO/logs/mute/0_gt_wavs/mute48k.wav|$REPO/logs/mute/3_feature768/mute.npy|$REPO/logs/mute/2a_f0/mute.wav.npy|$REPO/logs/mute/2b-f0nsf/mute.wav.npy|0" >> $EXP_DIR/filelist.txt; done
wc -l $EXP_DIR/filelist.txt                 # = 切片数 + 2

export RVC_CUDA_GRAPH=0
nohup python train/train.py -e "$EXP" -sr 48k -f0 1 -bs 8 -g 0 -te 200 -se 50 \
  -pg assets/pretrained_v2/f0G48k.pth -pd assets/pretrained_v2/f0D48k.pth \
  -l 1 -c 0 -sw 1 -v v2 > $EXP_DIR/train.log 2>&1 &
echo $! > $EXP_DIR/train.pid
tail -f $EXP_DIR/train.log                  # 约 1.9–2.9 秒/轮；看到「训练已完成，正在保存最终模型」即完成
```

### 5.4 索引

```bash
python train/train_index.py "$EXP" v2 assets/indices $(nproc)
# → logs/$EXP/added_IVF100_Flat_nprobe_4_<EXP>_v2.index（并软链到 assets/indices/）
ls logs/$EXP/*.index assets/weights/$EXP*.pth
```

> 5.1–5.4 已封装为 `scripts/rvc_train.sh`（在 GPU 机器上跑，环境变量 `RVC_REPO` / `WORK` / `LOGS_DIR` 同上）。

## 5-B. 人声分离也在 GPU 上做（audio-separator + BS-RoFormer）

**为什么**：云 GPU 按量计费，开机期间 GPU 空转 = 白花钱；BS-RoFormer 在 3080 Ti 上 GPU 100% 占用、约 3.2 GB 显存，**整曲 4:54 只花 2 分 09 秒（144 切片，RTF 0.44）**；同一模型在本机 CPU（6 线程）上 30 s 就要 12–13 分钟，整曲外推 1 小时以上——差约 40 倍。

### 装（每台机器 / 每次重装一次，约 9 分钟）

```bash
source /root/miniconda3/etc/profile.d/conda.sh && conda activate rvc      # 用它的 python 建 venv
python -m venv --system-site-packages $WORK/as_venv            # 独立 venv；别 pip 进 rvc 环境
$WORK/as_venv/bin/pip install -q audio-separator==0.49.2       # 静默装约 8–9 分钟
$WORK/as_venv/bin/python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
# 实测输出：2.16.0+cu132 True
```

- 模型（~610 MB）：**别在远端现下**（网络可能慢/失败）。把已验证的 `model_bs_roformer_ep_317_sdr_12.9755.ckpt` 和同名 `.yaml` 直接 scp 到 `$WORK/as_models/`（实测 scp 179 s）。

### 跑（长任务 nohup 后台）

```bash
$WORK/as_venv/bin/audio-separator $WORK/song_full.wav \
  --model_filename model_bs_roformer_ep_317_sdr_12.9755.ckpt \
  --model_file_dir $WORK/as_models \
  --output_dir $WORK/sep_out \
  --output_format WAV --log_level info > $WORK/sep.log 2>&1 &
nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader     # 应看到 100 %, ~3247 MiB
```

- **CLI 没有 `--device` 参数**：`torch.cuda.is_available()` 为真就自动走 GPU，日志打印 `CUDA is available in Torch, setting Torch device to CUDA`；用 `grep -iE 'cuda|duration' sep.log` 确认。
- 产物：`<name>_(Vocals)_...wav` 和 `..._(Instrumental)_...wav`，采样率/位深沿用输入（24-bit 源 → PCM_24，正常）；两轨相加 ≈ 原曲（实测 corr 1.0000）。
- 下载：`scp` 回本机 `cover/separated/<歌>/`。
- **30 s 试音片段**：从整曲分离产物按原曲区间直接截（实测与“单独对 30 s 跑一次分离” corr 0.9996 / 0.9997，等价），不要再为 30 s 单独跑一遍分离。
- 分离期间不要同时跑 RVC 训练/推理（会互相拖慢）；顺序：先分离 → 再训练/推理。
- 仓库脚本 `scripts/separate_vocals.py` 也支持这套命令（`--model-dir $WORK/as_models`）。

## 6. 推理（Python API，不用开 WebUI）

`scripts/rvc_infer.py` 放到 `$WORK/scripts/`，环境变量传参执行：

```bash
cd $RVC_REPO
RVC_MODEL=myvoice.pth RVC_INDEX="$PWD/logs/myvoice/added_IVF100_Flat_nprobe_4_myvoice_v2.index" \
RVC_IN=$WORK/infer/target_vocal.wav RVC_OUT=$WORK/out/vocal_rvc.wav \
RVC_F0UP=0 RVC_INDEX_RATE=0.75 RVC_RMS=0.25 RVC_PROTECT=0.33 \
python $WORK/scripts/rvc_infer.py
```

脚本做了什么（手写时的硬性要求）：

- import 前 `os.chdir(RVC_REPO)` 并设 `weight_root=assets/weights`、`index_root=logs`、`outside_index_root=assets/indices`、`rmvpe_root=assets/rmvpe`；
- 不接受命令行参数（`Config()` 的 `argparse` 会吃 `sys.argv`）；
- `vc.get_vc(model)` 只传 sid（兼容返回 5 元组的新旧 fork）；
- 输出前若 `abs(audio).max() > 1.5` 就 `/32768.0`（新版 fork 返回 int16 量级），再 `sf.write(..., PCM_16)`，并打印 sr / shape / peak。

实测 30 s 音频 ≈ **4.5 s**（特征 0.4 + F0 2.9 + 合成 1.2）；输入必须是**在调的原唱人声**（分离得到的 `*_人声_*.wav`）。

## 7. 拷回本地 + 混音

```powershell
# 远程用 scp（本地机器直接拷）—— 模型三件套（最终 + 中间权重 + 索引 + config）
scp -P <端口> -o BatchMode=yes <user>@<host>:$RVC_REPO/assets/weights/myvoice*.pth "cover\rvc_models\myvoice-v1\"
scp -P <端口> -o BatchMode=yes <user>@<host>:$RVC_REPO/logs/myvoice/*.index "cover\rvc_models\myvoice-v1\"
scp -P <端口> -o BatchMode=yes <user>@<host>:$RVC_REPO/logs/myvoice/config.json "cover\rvc_models\myvoice-v1\"
# 干声
scp -P <端口> -o BatchMode=yes <user>@<host>:$WORK/out/vocal_rvc.wav "cover\rvc_out\song-vocal-rvc.wav"
```

本机混音（只出 wav，不导 mp3；给几个 `伴奏名=路径` 就出几份 wav，详见 [06](06-翻唱混音与交付.md)）：

```powershell
python -X utf8 scripts\remix.py "cover\rvc_out\song-vocal-rvc.wav" `
  "官方伴奏=cover\song-30s-伴奏.wav" "BSR分离伴奏=cover\separated\song-30s-伴奏-BS-RoFormer.wav" `
  --out-dir output
```

## 8. 收尾 / 下次再来

- **云 GPU**：控制台「关机」→ 停止计费；长时间关机实例会被释放、盘上数据清空 → 模型/产物先下载。下次开机：端口/域名可能变 → 重新取登录指令；盘还在就跳过 §3 建目录，但**新 ssh 会话**照样要重新 `conda activate rvc; cd $RVC_REPO; export PYTHONPATH=$PWD`；换了新机器 → 从 §1/§3 重来。
- **本地机器**：换机器或重装环境时重做 §3，并把备份的 `.pth`/`.index`/`config.json` 拷回 `assets/weights/` 与 `logs/<exp>/` 即可直接用。

## 9. 踩坑总表（RVC 自身）

| # | 症状 / 现象 | 原因 | 解法 |
|---|---|---|---|
| 1 | 训练报「没有可用于训练的有效音频」/ filelist 为空 / 缺 mute | `logs` 是软链但目标目录没建，`logs/mute` 不存在 | `mkdir -p $LOGS_DIR` → `cp -rn $RVC_REPO/mute_base/. $LOGS_DIR/mute/` |
| 2 | `train.py` 崩 / `logs/<exp>/config.json` 不存在 | 只建了 `logs/<exp>`，没复制 config | `mkdir -p logs/<exp> && cp configs/v2/48k.json logs/<exp>/config.json` |
| 3 | 自己写推理脚本 `KeyError: 'rmvpe_root'` | 没设环境变量 | import 前设 `rmvpe_root=assets/rmvpe` + `weight_root` `index_root` `outside_index_root` |
| 4 | 推理脚本报 `unrecognized arguments: ...` 或 `get_vc` 找不到模型 | `Config()` 的 `argparse.parse_args()` 吃 `sys.argv`；权重/索引是相对路径 | 推理脚本**不带命令行参数**（用环境变量传参）；先 `cd $RVC_REPO` 再 import |
| 5 | `get_vc` 报找不到 `.index` / 传 `trained` 名报错 | 传了 `trained...` 名字 | 传 `logs/<exp>/added_IVF100_Flat_nprobe_4_<exp>_v2.index` |
| 6 | 本机混音 `assert sr2 == sr` 失败 | RVC 输出 48k，伴奏 44.1k | 混音前 `resample_poly(acc, sr, sr2)`（`scripts/remix.py` 已处理） |
| 7 | 混音后人声发尖、不像 | 干声偏暗（频谱重心 ~330 Hz vs 原唱 ~544 Hz）被过度提亮；或用了分离伴奏 | 轻度提亮（+3 dB@2.8k 量级）；**优先官方伴奏版**；别照搬零样本时代的 +6.5 dB 猛提亮 |
| 8 | 训练完成但「像但虚」 | 数据只有 82 s（官方建议 ≥10 分钟） | 补干音到 5–10 分钟重训（最有效）；或换中间权重、调 index_rate/protect |
| 9 | 传素材后文件名乱码/失败 | 中文文件名 | 先复制成 ASCII 名（`dry1.wav` 等）再传 |
| 10 | 训练日志看起来卡住 | 正常：每轮 1–2 秒，log 刷新不勤 | `tail -f logs/<exp>/train.log`；看到「训练已完成，正在保存最终模型」为止 |
| 11 | 显存不够 / 变慢 | batch 偏大或数据太大 | 10 分钟数据把 `-bs` 降到 4；数据放数据盘 |
| 12 | 网页 UI 打不开（可选功能） | `start_webui.sh` 默认端口不是平台映射的端口 | `bash start_webui.sh 6006`（按平台映射端口传） |
| 13 | AMD 显卡跑不起来 | 这套环境依赖 CUDA | 用 NVIDIA 显卡机器或云 GPU |
| 14 | `ValueError: too many values to unpack (expected 3)`（`info, _p0, _p1 = vc.get_vc(model, p, p)`） | 新版 fork `get_vc(sid, *to_return_protect)` 返回 5 元组 | 只传 sid：`vc.get_vc(model)` |
| 15 | 推理「成功」但 wav 是满刻度噪声（RMS 0.0 dBFS），内存数组峰值 ~20000+ | `vc_single` 返回 int16 量级，直接按 float 写 PCM_16 被削波 | 写盘前 `if abs(audio).max() > 1.5: audio /= 32768.0`（`scripts/rvc_infer.py` 已修） |
| 16 | 本地 Windows 跑 audio-separator 到 100% 抛 `BatchSeparationError ... pydub: [Errno 2] No usable temporary directory found` | 输入中文名 → pydub 临时文件名写不了 | 输入复制成 ASCII 名 + `TEMP/TMP/TMPDIR` 指向 ASCII 可写目录（`scripts/separate_vocals.py` 已处理） |
| 17 | GPU 上 `pip install -q audio-separator` 好几分钟没输出 | venv 静默装依赖（含自带 torch），实测约 8–9 分钟 | `ps aux \| grep 'pip install'` 看进程；装完验证 `torch.cuda.is_available()` 为 True |
| 18 | 云 GPU 开着（0% 占用）却在本机 CPU 等分离十几分钟 | GPU 机器上没装 audio-separator | 用 §5-B 在 GPU 上装独立 venv，整曲 2 分钟出两轨 |
| 19 | GPU 分离输出是 `PCM_24` 不是 16-bit | 输入原曲是 24-bit，工具沿用位深 | 正常；混音/截 30 s 时按 float 读入即可 |

## 10. 实测环境（附录，可替换成任意 NVIDIA GPU 机器）

| 项 | 值 |
|---|---|
| 显卡 | RTX 3080 Ti 12GB ×1（按量云实例；本地 NVIDIA 卡命令相同，未单独实测） |
| 环境 | 社区镜像基于 RVC-Boss RVC-WebUI-20260723 整合包；conda 环境 `rvc`（Python 3.12，torch CUDA 12.8）；`logs` 软链到数据盘；数据盘 50GB |
| 依赖版本 | RVC 整合包自带 torch 2.7.1+cu128；audio-separator 0.49.2 独立 venv 内 torch 2.16.0+cu132 |
| 分离 | BS-RoFormer，整曲 294 s → 144 切片 2 分 09 秒，显存 ~3247 MiB，输出 PCM_24 |

## 11. 关联

- [02 · 伴奏制作与 BS-RoFormer 人声分离](02-伴奏制作与BS-RoFormer人声分离.md)
- [03 · RVC 音色训练与歌声转换方法论](03-RVC音色训练与歌声转换方法论.md)
- [06 · 翻唱混音与交付](06-翻唱混音与交付.md)
- `scripts/rvc_train.sh` · `scripts/rvc_infer.py` · `scripts/separate_vocals.py` · `scripts/remix.py`