# VideoTranslator

Language: English | [简体中文](README.zh-CN.md)

Generate English→Chinese bilingual subtitles for videos and optionally mux them into the video container. Uses faster‑whisper for transcription and MarianMT (Helsinki‑NLP) for EN→ZH machine translation. Includes a soft‑mux or burn‑in step via ffmpeg.

---

## Features

- Transcribe to English SRT via faster‑whisper
- Batch EN→ZH translation with GPU auto‑use when available
- Outputs: `*.en.srt`, `*.zh.srt`, `*.bilingual.srt`
- Soft‑mux subtitles into video or burn‑in via ffmpeg
- Simple glossary pre/post replacements

---

## Requirements

- Python 3.8+
- Python packages:
  - faster-whisper
  - pysrt
  - transformers
  - torch
  - sentencepiece
- ffmpeg (for muxing/burn‑in)

GPU is optional. Torch + faster‑whisper and MarianMT will automatically use CUDA if available.

---

## Install

Conda (recommended):

```bash
conda env create -f env.yaml
conda activate whisper
```

Notes:
- The provided `env.yaml` includes CUDA-enabled PyTorch and dependencies. If you are on CPU-only or a different CUDA toolchain, adjust `env.yaml` accordingly or use the pip alternative below.
- Ensure `ffmpeg` is installed and on PATH (e.g., macOS: `brew install ffmpeg`).

Pip alternative:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install --upgrade pip
pip install faster-whisper pysrt transformers torch sentencepiece
```

Tips:
- For the best Torch build (CUDA vs CPU), follow https://pytorch.org/ to install a matching wheel.
- On macOS/Linux, ensure `ffmpeg` is installed and on PATH (e.g., `brew install ffmpeg`).

---

## Quick Start

1) Put your videos under `videos/` (or point to another folder).
2) Generate subtitles (EN → ZH + bilingual):

```bash
python make_bilingual_subs.py --videos videos \
  --model large-v3 --device auto --compute float16 --language en
```

This creates `*.en.srt`, `*.zh.srt`, `*.bilingual.srt` next to each video.

3) Mux subtitles into the videos (soft‑mux or burn‑in):

```bash
# Soft-mux (no re-encode)
python mux_bilingual.py --videos videos --inplace

# Burn-in (re-encode, better compatibility)
python mux_bilingual.py --videos videos --burn --inplace --crf 18 --preset medium
```

---

## CLI Overview

- `make_bilingual_subs.py`
  - `--videos`: Input folder (default: `videos`)
  - `--model`: faster‑whisper model name/path (default: `large-v3`)
  - `--device`: `auto` | `cpu` | `cuda` (default: `cuda`)
  - `--compute`: compute type for faster‑whisper, e.g. `int8` | `float16` | `float32`
  - `--language`: transcription language hint, use `None` to auto-detect (default: `en`)
  - `--overwrite`: Re‑transcribe/translate even if outputs exist
  - `--limit`: Max characters per line when wrapping (default: 42)

- `srt_en2zh_bilingual.py` (for existing English SRT)
  - Usage: `python srt_en2zh_bilingual.py path/to/video.en.srt --zh out.zh.srt --bi out.bilingual.srt --limit 42`

- `mux_bilingual.py`
  - `--videos`: Input folder (default: `videos`)
  - `--suffix`: Subtitle suffix to pair (default: `.bilingual.srt`)
  - `--ffmpeg`: ffmpeg binary name/path (default: `ffmpeg`)
  - `--burn`: Burn-in subtitles (re-encode with libx264)
  - `--inplace`: Write output next to the input file
  - `--outdir`: Output directory (default: `<videos>/muxed`)
  - `--force`: Overwrite existing outputs
  - `--lang`: Subtitle language metadata (default: `chi`)
  - `--title`: Subtitle track title (default: `Chinese+English`)
  - `--crf`: CRF for re-encode (default: 18)
  - `--preset`: x264 preset (default: `medium`)

---

## Examples

- End‑to‑end on default `videos/`:

```bash
python make_bilingual_subs.py --device auto --compute float16
python mux_bilingual.py --inplace
```

- Use an existing English SRT only for translation/muxing:

```bash
python srt_en2zh_bilingual.py movie.en.srt --zh movie.zh.srt --bi movie.bilingual.srt
python mux_bilingual.py --videos . --suffix .bilingual.srt --inplace
```

- Auto-detect language during transcription:

```bash
python make_bilingual_subs.py --language None
```

- Use a smaller whisper model for speed:

```bash
python make_bilingual_subs.py --model medium --device auto --compute float16
```

---

## Glossary

Customize pre/post replacements to normalize acronyms or fix translations in:

- `srt_en2zh_bilingual.py:7` (GLOSSARY_PRE)
- `srt_en2zh_bilingual.py:10` (GLOSSARY_POST)

---

## Notes

- Supported video formats: `.mkv`, `.mp4`, `.mov`, `.m4v`, `.avi`.
- MP4 soft‑mux uses `mov_text` internally for best compatibility.
- Translation quality varies; consider reviewing important content.
- Line wrapping limit (`--limit`) helps readability on small screens.

---

## Troubleshooting

- ffmpeg not found: Install ffmpeg and ensure it is on PATH.
- Torch CUDA: Install the correct CUDA build of PyTorch from pytorch.org.
- Burn‑in requires ffmpeg with `libass`.

---

## Acknowledgements

- Transcription: faster‑whisper
- Translation: Helsinki‑NLP MarianMT (opus‑mt‑en‑zh)
- Muxing: ffmpeg
