## 视频字幕双语工具（VideoTranslator）

语言：简体中文 | [English](README.md)

为视频批量生成英文→中文的双语字幕，并可选择把字幕软挂载或烧录进视频。转写使用 faster‑whisper，翻译使用 MarianMT（Helsinki‑NLP）。可通过 ffmpeg 进行软封装或字幕烧录。

---

## 功能

- 使用 faster‑whisper 生成英文 SRT
- EN→ZH 批量机器翻译（若有 GPU 自动使用）
- 产物包含：`*.en.srt`、`*.zh.srt`、`*.bilingual.srt`
- 通过 ffmpeg 进行软封装或字幕烧录
- 支持简单的术语表前后替换

---

## 环境依赖

- Python 3.8+
- Python 依赖：
  - faster-whisper
  - pysrt
  - transformers
  - torch
  - sentencepiece
- ffmpeg（用于封装或烧录）

可选使用 GPU。若系统支持 CUDA，Torch、faster‑whisper 与 MarianMT 将自动使用 GPU。

---

## 安装

Conda（推荐）：

```bash
conda env create -f env.yaml
conda activate whisper
```

说明：
- 仓库提供的 `env.yaml` 已包含支持 CUDA 的 PyTorch 与相关依赖。如为纯 CPU 环境或你的 CUDA 版本不同，请按需修改 `env.yaml`，或使用下方 pip 方案。
- 请确保系统已安装 `ffmpeg` 且在 PATH 中（例如 macOS: `brew install ffmpeg`）。

pip 备用方案：

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install --upgrade pip
pip install faster-whisper pysrt transformers torch sentencepiece
```

提示：
- 为匹配你机器的 CUDA/CPU 环境，请参考 https://pytorch.org/ 安装合适的 PyTorch 版本。
- macOS/Linux 请先安装 `ffmpeg` 并确保在 PATH 中（如 `brew install ffmpeg`）。

---

## 快速开始

1) 将视频放入 `videos/` 目录（或指定其他目录）。
2) 生成字幕（英文→中文 + 双语）：

```bash
python make_bilingual_subs.py --videos videos \
  --model large-v3 --device auto --compute float16 --language en
```

会在视频同目录生成：`*.en.srt`、`*.zh.srt`、`*.bilingual.srt`。

3) 将字幕封装/烧录进视频：

```bash
# 软封装（不重编码）
python mux_bilingual.py --videos videos --inplace

# 烧录（重编码，兼容性更好）
python mux_bilingual.py --videos videos --burn --inplace --crf 18 --preset medium
```

---

## 命令说明

- `make_bilingual_subs.py`
  - `--videos`：输入文件夹（默认 `videos`）
  - `--model`：faster‑whisper 模型名称/路径（默认 `large-v3`）
  - `--device`：`auto` | `cpu` | `cuda`（默认 `cuda`）
  - `--compute`：faster‑whisper 计算类型，例如 `int8` | `float16` | `float32`
  - `--language`：转写语言提示，设为 `None` 可自动检测（默认 `en`）
  - `--overwrite`：若已存在输出也重新转写/翻译
  - `--limit`：自动换行每行最大字符数（默认 42）

- `srt_en2zh_bilingual.py`（已有英文 SRT 时使用）
  - 用法：`python srt_en2zh_bilingual.py path/to/video.en.srt --zh out.zh.srt --bi out.bilingual.srt --limit 42`

- `mux_bilingual.py`
  - `--videos`：输入文件夹（默认 `videos`）
  - `--suffix`：要配对的字幕后缀（默认 `.bilingual.srt`）
  - `--ffmpeg`：ffmpeg 二进制名称/路径（默认 `ffmpeg`）
  - `--burn`：字幕烧录（libx264 重编码）
  - `--inplace`：将输出写到输入文件同目录
  - `--outdir`：输出目录（默认 `<videos>/muxed`）
  - `--force`：覆盖已存在的输出
  - `--lang`：字幕语言元数据（默认 `chi`）
  - `--title`：字幕轨道标题（默认 `Chinese+English`）
  - `--crf`：重编码 CRF（默认 18）
  - `--preset`：x264 预设（默认 `medium`）

---

## 使用示例

- 在默认 `videos/` 下的一条龙：

```bash
python make_bilingual_subs.py --device auto --compute float16
python mux_bilingual.py --inplace
```

- 仅使用现有英文 SRT 来翻译/封装：

```bash
python srt_en2zh_bilingual.py movie.en.srt --zh movie.zh.srt --bi movie.bilingual.srt
python mux_bilingual.py --videos . --suffix .bilingual.srt --inplace
```

- 自动检测转写语言：

```bash
python make_bilingual_subs.py --language None
```

- 使用较小的 whisper 模型以提升速度：

```bash
python make_bilingual_subs.py --model medium --device auto --compute float16
```

---

## 术语表

可在以下位置自定义术语表，进行翻译前标准化或翻译后修正：

- `srt_en2zh_bilingual.py:7`（GLOSSARY_PRE）
- `srt_en2zh_bilingual.py:10`（GLOSSARY_POST）

---

## 说明

- 支持的视频格式：`.mkv`、`.mp4`、`.mov`、`.m4v`、`.avi`。
- 对 MP4 软封装会使用 `mov_text` 字幕编码以提升兼容性。
- 机器翻译质量依语境而异，重要内容建议人工校对。
- `--limit` 可控制每行长度以提升可读性。

---

## 常见问题

- 找不到 ffmpeg：请安装并确保其在 PATH 中。
- CUDA 设置：请从 pytorch.org 安装与你环境匹配的 PyTorch（CUDA/CPU）。
- 字幕烧录需要 ffmpeg 编译时包含 `libass` 支持。

---

## 致谢

- 转写：faster‑whisper
- 翻译：Helsinki‑NLP MarianMT（opus‑mt‑en‑zh）
- 封装：ffmpeg
