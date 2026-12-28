# SeedVC/ · 第三方 Seed-VC 仓库占位

本目录在仓库里只是一个**占位 + 说明**：上游 Seed-VC（[Plachtaa/Seed-VC](https://github.com/Plachtaa/Seed-VC)）源码、模型与虚拟环境都很大，**不入库**（见根目录 `.gitignore`）。

## 用法

- 想跑零样本歌声转换（SVC），把上游 clone 到 `tmp/SeedVC/`（`tmp/` 已被忽略，不会污染仓库）：

```bash
git clone https://github.com/Plachtaa/Seed-VC.git tmp/SeedVC
cd tmp/SeedVC
python -m venv .venv && .venv/bin/pip install -r requirements.txt
python ../scripts/svc_seedvc.py --source <原唱人声.wav> --target <参考干音.wav> --out-dir <输出目录>
```

- 也可以直接把上游 clone 到本目录（`SeedVC/` 下只有本 `README.md` 被跟踪，其余内容被忽略）；但不要 `git add` 它，也不要在外层仓库对它做 `git clean`。
- 方法、参数与实测结论见 [docs/05-Seed-VC零样本歌声转换.md](../docs/05-Seed-VC零样本歌声转换.md)。