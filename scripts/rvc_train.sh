#!/usr/bin/env bash
# RVC 训练一键脚本：切分 → F0(rmvpe)/HuBERT → filelist.txt → train.py → train_index.py
# 在 GPU 机器上跑（conda 环境已激活 rvc，RVC-Boss 整合包）。
#
# 用法：
#   RVC_REPO=/path/to/Retrieval-based-Voice-Conversion-WebUI \
#   WORK=$HOME/rvc_work LOGS_DIR=$HOME/rvc_logs \
#   bash scripts/rvc_train.sh <dataset-dir> <exp-name> [--bg]
#
#   环境变量（都有实测默认值）：
#     RVC_REPO    RVC 根目录（必填）
#     WORK        数据/工作目录（默认 $HOME/rvc_work）
#     LOGS_DIR    训练日志目录（默认 $RVC_REPO/logs；若是软链请传它的目标）
#     SR=48k VER=v2 EPOCHS=200 BS=8 SAVE_EVERY=50 PER=3.7 PRETRAINED=assets/pretrained_$VER
#   --bg          训练 + 索引放 nohup 后台跑，日志写 logs/<exp>/train.log
#
# 详见 docs/04-RVC与GPU环境部署全流程.md §5。
set -euo pipefail

if [ $# -lt 2 ]; then
  sed -n '2,16p' "$0" >&2
  exit 1
fi
DATA="$1"; EXP="$2"; BG="${3:-}"

: "${RVC_REPO:?请先 export RVC_REPO=<RVC 根目录>}"
WORK="${WORK:-$HOME/rvc_work}"
LOGS_DIR="${LOGS_DIR:-$RVC_REPO/logs}"
SR="${SR:-48k}"; VER="${VER:-v2}"; EPOCHS="${EPOCHS:-200}"; BS="${BS:-8}"
SAVE_EVERY="${SAVE_EVERY:-50}"; PER="${PER:-3.7}"; PRETRAINED="${PRETRAINED:-assets/pretrained_$VER}"
SR_NUM="${SR%k}000"
case "$VER" in
  v2) FEAT_DIR="3_feature768" ;;
  *)  FEAT_DIR="3_feature256" ;;
esac

cd "$RVC_REPO"
export PYTHONPATH="$PWD"
export RVC_CUDA_GRAPH=0

mkdir -p "$LOGS_DIR" "$WORK"
if [ ! -f "$LOGS_DIR/mute/0_gt_wavs/mute48k.wav" ]; then
  mkdir -p "$LOGS_DIR/mute"
  cp -rn mute_base/. "$LOGS_DIR/mute/"
fi
mkdir -p "logs/$EXP"
[ -f "logs/$EXP/config.json" ] || cp "configs/$VER/$SR.json" "logs/$EXP/config.json"

echo "== [1/5] preprocess"
python train/preprocess.py "$DATA" "$SR_NUM" 4 "$PWD/logs/$EXP" False "$PER"

echo "== [2/5] F0 (rmvpe, cuda) + HuBERT ($VER)"
python train/dataset/extract_f0.py cuda 1 0 0 "$PWD/logs/$EXP" True
python train/dataset/extract_hubert_feature.py cuda 1 0 0 "$PWD/logs/$EXP" "$VER" True

echo "== [3/5] filelist.txt"
EXP_DIR="$PWD/logs/$EXP"; REPO="$PWD"
> "$EXP_DIR/filelist.txt"
for f in "$EXP_DIR"/0_gt_wavs/*.wav; do
  n="$(basename "$f" .wav)"
  echo "$EXP_DIR/0_gt_wavs/$n.wav|$EXP_DIR/$FEAT_DIR/$n.npy|$EXP_DIR/2a_f0/$n.wav.npy|$EXP_DIR/2b-f0nsf/$n.wav.npy|0" >> "$EXP_DIR/filelist.txt"
done
for _ in 1 2; do
  echo "$REPO/logs/mute/0_gt_wavs/mute48k.wav|$REPO/logs/mute/$FEAT_DIR/mute.npy|$REPO/logs/mute/2a_f0/mute.wav.npy|$REPO/logs/mute/2b-f0nsf/mute.wav.npy|0" >> "$EXP_DIR/filelist.txt"
done
echo "filelist lines: $(wc -l < "$EXP_DIR/filelist.txt") (slices + 2 mute)"

TRAIN_CMD=(python train/train.py -e "$EXP" -sr "$SR" -f0 1 -bs "$BS" -g 0 -te "$EPOCHS" -se "$SAVE_EVERY"
  -pg "$PRETRAINED/f0G${SR}.pth" -pd "$PRETRAINED/f0D${SR}.pth" -l 1 -c 0 -sw 1 -v "$VER")
INDEX_CMD=(python train/train_index.py "$EXP" "$VER" assets/indices "$(nproc 2>/dev/null || echo 4)")

# 把 [4/5] train 与 [5/5] index 写成一个 runner，前台/后台都能用
RUN="$EXP_DIR/run_train.sh"
{
  echo '#!/usr/bin/env bash'
  echo 'set -euo pipefail'
  echo "cd $(printf '%q' "$PWD")"
  echo "export PYTHONPATH=$(printf '%q' "$PWD"); export RVC_CUDA_GRAPH=0"
  echo 'echo "== [4/5] train"'
  printf '%q ' "${TRAIN_CMD[@]}"; echo
  echo 'echo "== [5/5] index"'
  printf '%q ' "${INDEX_CMD[@]}"; echo
} > "$RUN"
chmod +x "$RUN"

LOG="$EXP_DIR/train.log"
if [ "$BG" = "--bg" ]; then
  nohup bash "$RUN" > "$LOG" 2>&1 &
  echo $! > "$EXP_DIR/train.pid"
  echo "started pid=$(cat "$EXP_DIR/train.pid"); tail -f $LOG"
else
  bash "$RUN" 2>&1 | tee "$LOG"
fi