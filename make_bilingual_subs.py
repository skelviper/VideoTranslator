"""
Batch-generate bilingual (EN + ZH) subtitles for all videos under `videos/`.

Pipeline per video:
  1) Transcribe to English SRT via faster-whisper
  2) Translate EN->ZH and write bilingual SRT using existing utilities

Requirements (install if missing):
  pip install faster-whisper pysrt transformers torch sentencepiece

Notes:
  - Configure whisper model/device via CLI flags.
  - Outputs next to each video as: *.en.srt, *.zh.srt, *.bilingual.srt
"""

import argparse
import math
import sys
from pathlib import Path
from typing import Iterable, List, Tuple, Optional


def sec_to_srt_ts(t: float) -> str:
    if t < 0:
        t = 0
    ms = int(round((t - math.floor(t)) * 1000))
    s = int(t)
    hh = s // 3600
    mm = (s % 3600) // 60
    ss = s % 60
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def find_videos(root: Path, exts: Tuple[str, ...]) -> List[Path]:
    files: List[Path] = []
    for p in sorted(root.iterdir()):
        if p.is_file() and p.suffix.lower() in exts:
            files.append(p)
    return files


def transcribe_to_en_srt(
    video_path: Path,
    out_srt: Path,
    model_name: str,
    device: str,
    compute_type: str,
    language: Optional[str] = "en",
    vad_filter: bool = True,
    beam_size: int = 5,
) -> None:
    from faster_whisper import WhisperModel

    model = WhisperModel(model_name, device=device, compute_type=compute_type)
    segments, info = model.transcribe(
        str(video_path),
        language=language,
        vad_filter=vad_filter,
        beam_size=beam_size,
    )
    out_srt.parent.mkdir(parents=True, exist_ok=True)
    with out_srt.open("w", encoding="utf-8") as f:
        for idx, seg in enumerate(segments, start=1):
            start = sec_to_srt_ts(seg.start)
            end = sec_to_srt_ts(seg.end)
            text = (seg.text or "").strip()
            f.write(f"{idx}\n{start} --> {end}\n{text}\n\n")


def translate_en_to_bilingual(
    en_srt: Path,
    zh_srt: Path,
    bi_srt: Path,
    tok,
    mt,
    device,
    line_limit: int = 42,
) -> None:
    # Reuse utilities from srt_en2zh_bilingual to avoid duplication and load model once
    import re
    import pysrt
    import srt_en2zh_bilingual as bi

    subs_en = pysrt.open(str(en_srt), encoding="utf-8")
    lines_en = [s.text for s in subs_en]

    lines_zh = bi.translate_batch(lines_en, tok, mt, device)

    zh_srt.parent.mkdir(parents=True, exist_ok=True)
    with zh_srt.open("w", encoding="utf-8") as fz, bi_srt.open("w", encoding="utf-8") as fb:
        for s, zh in zip(subs_en, lines_zh):
            start = f"{s.start.hours:02d}:{s.start.minutes:02d}:{s.start.seconds:02d},{s.start.milliseconds:03d}"
            end = f"{s.end.hours:02d}:{s.end.minutes:02d}:{s.end.seconds:02d},{s.end.milliseconds:03d}"
            en_txt = re.sub(r"\s+", " ", s.text).strip()
            zh_txt = zh.replace("（", "(").replace("）", ")").strip()
            zh_txt = bi.wrap_lines(zh_txt, limit=line_limit)

            # zh only
            fz.write(f"{s.index}\n{start} --> {end}\n{zh_txt}\n\n")
            # bilingual (zh above, en below)
            bi_txt = f"{zh_txt}\n{bi.wrap_lines(en_txt, limit=line_limit)}"
            fb.write(f"{s.index}\n{start} --> {end}\n{bi_txt}\n\n")


def process_all(
    videos_dir: Path,
    model_name: str,
    device: str,
    compute_type: str,
    language: Optional[str],
    overwrite: bool,
    exts: Tuple[str, ...],
    line_limit: int,
) -> None:
    import srt_en2zh_bilingual as bi

    vids = find_videos(videos_dir, exts)
    if not vids:
        print(f"No videos found under: {videos_dir}")
        return

    print(f"Found {len(vids)} video(s) in {videos_dir}")
    # Load MT once
    print("Loading EN->ZH translation model ...")
    tok, mt, device_mt = bi.load_mt()
    print(f"[MT] device={device_mt}")
    for i, vp in enumerate(vids, 1):
        stem = vp.stem
        en_srt = vp.with_suffix(".en.srt")
        en_srt_alt = vp.with_suffix(".srt")  # treat as EN if present
        zh_srt = vp.with_suffix(".zh.srt")
        bi_srt = vp.with_suffix(".bilingual.srt")

        print(f"[{i}/{len(vids)}] {vp.name}")

        try:
            en_src_for_translate = None
            if overwrite:
                print("  -> Overwrite enabled; transcribing to EN SRT...")
                transcribe_to_en_srt(
                    vp,
                    en_srt,
                    model_name=model_name,
                    device=device,
                    compute_type=compute_type,
                    language=language,
                )
                en_src_for_translate = en_srt
            else:
                if en_srt.exists():
                    print("  -> Found existing EN SRT (*.en.srt)")
                    en_src_for_translate = en_srt
                elif en_srt_alt.exists():
                    print("  -> Found existing SRT (*.srt); using as English")
                    en_src_for_translate = en_srt_alt
                else:
                    print("  -> Transcribing to EN SRT...")
                    transcribe_to_en_srt(
                        vp,
                        en_srt,
                        model_name=model_name,
                        device=device,
                        compute_type=compute_type,
                        language=language,
                    )
                    en_src_for_translate = en_srt

            if overwrite or not (zh_srt.exists() and bi_srt.exists()):
                print("  -> Translating to ZH and bilingual SRT...")
                translate_en_to_bilingual(
                    en_src_for_translate or en_srt,
                    zh_srt,
                    bi_srt,
                    tok,
                    mt,
                    device_mt,
                    line_limit=line_limit,
                )
            else:
                print("  -> ZH and bilingual SRT exist; skipping translation")
        except Exception as e:
            print(f"  !! Error processing {vp.name}: {e}")


def main(argv: Iterable[str] = None) -> int:
    ap = argparse.ArgumentParser(description="Generate EN+ZH subtitles for videos/")
    ap.add_argument("--videos", default="videos", help="Input videos directory (default: videos)")
    ap.add_argument("--model", default="large-v3", help="faster-whisper model or path (default: large-v3)")
    ap.add_argument("--device", default="cuda", choices=["auto", "cpu", "cuda"], help="Inference device (default: cuda)")
    ap.add_argument("--compute", default="float32", help="faster-whisper compute_type (e.g., int8, float16, float32)")
    ap.add_argument("--language", default="en", help="Transcription language hint (default: en; use 'None' to auto-detect)")
    ap.add_argument("--overwrite", action="store_true", help="Overwrite existing outputs")
    ap.add_argument("--limit", type=int, default=42, help="Max chars per line for wrapping (default: 42)")
    args = ap.parse_args(list(argv) if argv is not None else None)

    videos_dir = Path(args.videos)
    if args.device == "auto":
        # lazy auto selection
        try:
            import torch  # type: ignore
            device = "cuda" if torch.cuda.is_available() else "cpu"
        except Exception:
            device = "cpu"
    else:
        device = args.device

    language: Optional[str] = None if str(args.language).lower() == "none" else args.language
    process_all(
        videos_dir=videos_dir,
        model_name=args.model,
        device=device,
        compute_type=args.compute,
        language=language,
        overwrite=args.overwrite,
        exts=(".mkv", ".mp4", ".mov", ".m4v", ".avi"),
        line_limit=args.limit,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
