"""
Mux bilingual subtitles into videos.

Default behavior: soft-mux the bilingual SRT into the container without re-encoding
using ffmpeg. Optionally, use --burn to hardcode (burn-in) subtitles, which re-encodes
video. Output files are written alongside the originals or into an --outdir.

Examples:
  python mux_bilingual.py                         # scan ./videos, soft-mux *.bilingual.srt
  python mux_bilingual.py --burn --inplace        # hard burn-in, write *.withsubs.ext next to video
  python mux_bilingual.py --videos mydir --outdir muxed

Requirements: ffmpeg must be installed and on PATH.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path
from typing import Iterable, List, Tuple


VIDEO_EXTS = (".mkv", ".mp4", ".mov", ".m4v", ".avi")


def find_videos(root: Path, exts: Tuple[str, ...]) -> List[Path]:
    return [p for p in sorted(root.iterdir()) if p.is_file() and p.suffix.lower() in exts]


def ensure_ffmpeg(ffmpeg_bin: str) -> None:
    if shutil.which(ffmpeg_bin) is None:
        raise RuntimeError(
            f"ffmpeg not found (looked for '{ffmpeg_bin}'). Please install ffmpeg and ensure it's on PATH."
        )


def out_path_for(video: Path, outdir: Path | None, inplace: bool) -> Path:
    if inplace:
        return video.with_name(f"{video.stem}.withsubs{video.suffix}")
    else:
        od = outdir or video.parent / "muxed"
        od.mkdir(parents=True, exist_ok=True)
        return od / f"{video.stem}.withsubs{video.suffix}"


def soft_mux(ffmpeg_bin: str, video: Path, srt: Path, out_path: Path, lang: str, title: str) -> None:
    # Copy only video+audio from source, then add SRT as the single subtitle stream.
    # Ensures the added subtitle is s:s:0 for reliable metadata/disposition.
    is_mp4 = video.suffix.lower() == ".mp4"
    sub_codec = "mov_text" if is_mp4 else "srt"
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(video),
        "-i",
        str(srt),
        "-map",
        "0:v",
        "-map",
        "0:a?",
        "-map",
        "1:0",
        "-c",
        "copy",
        "-c:s",
        sub_codec,
        "-metadata:s:s:0",
        f"language={lang}",
        "-metadata:s:s:0",
        f"title={title}",
        "-disposition:s:0",
        "default",
        str(out_path),
    ]
    subprocess.run(cmd, check=True)


def burn_in(ffmpeg_bin: str, video: Path, srt: Path, out_path: Path, crf: int, preset: str) -> None:
    # Re-encode video with subtitles filter; keep audio as copy when possible.
    # Note: Requires ffmpeg built with libass.
    filter_arg = f"subtitles={srt.as_posix()}"
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(video),
        "-vf",
        filter_arg,
        "-c:v",
        "libx264",
        "-crf",
        str(crf),
        "-preset",
        preset,
        "-c:a",
        "copy",
        str(out_path),
    ]
    subprocess.run(cmd, check=True)


def process_all(
    videos_dir: Path,
    srt_suffix: str,
    ffmpeg_bin: str,
    burn: bool,
    inplace: bool,
    outdir: Path | None,
    force: bool,
    lang: str,
    title: str,
    crf: int,
    preset: str,
) -> None:
    ensure_ffmpeg(ffmpeg_bin)
    vids = find_videos(videos_dir, VIDEO_EXTS)
    if not vids:
        print(f"No videos found under: {videos_dir}")
        return
    print(f"Found {len(vids)} video(s) in {videos_dir}")

    for i, v in enumerate(vids, 1):
        srt = v.with_suffix(srt_suffix)
        if not srt.exists():
            # Try fallback: same-name .srt (if user manually named it)
            srt_alt = v.with_suffix(".srt")
            if srt_alt.exists():
                srt = srt_alt
            else:
                print(f"[{i}/{len(vids)}] Skip (no SRT): {v.name}")
                continue

        out_path = out_path_for(v, outdir, inplace)
        if out_path.exists() and not force:
            print(f"[{i}/{len(vids)}] Exists, skip: {out_path.name}")
            continue

        print(f"[{i}/{len(vids)}] {'Burn-in' if burn else 'Soft-mux'} -> {out_path.name}")
        try:
            if burn:
                burn_in(ffmpeg_bin, v, srt, out_path, crf=crf, preset=preset)
            else:
                soft_mux(ffmpeg_bin, v, srt, out_path, lang=lang, title=title)
        except subprocess.CalledProcessError as e:
            print(f"  !! ffmpeg failed for {v.name}: {e}")


def main(argv: Iterable[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Mux bilingual subtitles into videos using ffmpeg")
    ap.add_argument("--videos", default="videos", help="Input videos directory (default: videos)")
    ap.add_argument("--suffix", default=".bilingual.srt", help="Subtitle suffix to pair (default: .bilingual.srt)")
    ap.add_argument("--ffmpeg", default="ffmpeg", help="ffmpeg binary (default: ffmpeg)")
    ap.add_argument("--burn", action="store_true", help="Burn-in subtitles (re-encode video)")
    ap.add_argument("--inplace", action="store_true", help="Write output next to the original file")
    ap.add_argument("--outdir", help="Output directory (default: <videos>/muxed)")
    ap.add_argument("--force", action="store_true", help="Overwrite existing outputs")
    ap.add_argument("--lang", default="chi", help="Subtitle language code metadata (default: chi)")
    ap.add_argument("--title", default="Chinese+English", help="Subtitle track title (default: Chinese+English)")
    ap.add_argument("--crf", type=int, default=18, help="CRF for burn-in re-encode (default: 18)")
    ap.add_argument(
        "--preset",
        default="medium",
        help="x264 preset for burn-in encode (default: medium)",
    )
    args = ap.parse_args(list(argv) if argv is not None else None)

    videos_dir = Path(args.videos)
    outdir = Path(args.outdir) if args.outdir else None
    process_all(
        videos_dir=videos_dir,
        srt_suffix=args.suffix,
        ffmpeg_bin=args.ffmpeg,
        burn=args.burn,
        inplace=args.inplace,
        outdir=outdir,
        force=args.force,
        lang=args.lang,
        title=args.title,
        crf=args.crf,
        preset=args.preset,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
