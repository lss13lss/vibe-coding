from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

import imageio_ffmpeg
from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError


URL_PATTERN = re.compile(r"https?://[^\s,，。；;！!？?]+")


@dataclass
class TranscribeSegment:
    start: float
    end: float
    text: str


@dataclass
class TranscribeResult:
    source_url: str
    work_dir: str
    title: str | None
    platform_id: str | None
    uploader: str | None
    description: str | None
    transcript: str
    script: str
    language: str | None
    duration: float | None
    video_path: str | None
    audio_path: str | None
    segments: list[TranscribeSegment]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Download Douyin videos and extract speech locally.")
    parser.add_argument("--url", action="append", default=[], help="A single Douyin share URL. Can be repeated.")
    parser.add_argument("--input", type=Path, help="Text file with URLs, one per line or comma-separated.")
    parser.add_argument("--output-dir", type=Path, default=Path("douyin_transcriber/output"))
    parser.add_argument("--model", default="base", help="Whisper model name. Default: base")
    parser.add_argument("--language", default="zh", help="Language passed to Whisper. Default: zh")
    parser.add_argument("--cookies-from-browser", help="Browser profile for yt-dlp, e.g. safari, chrome")
    parser.add_argument("--keep-video", action="store_true", help="Keep downloaded mp4.")
    parser.add_argument("--keep-audio", action="store_true", help="Keep extracted wav.")
    return parser.parse_args()


def load_urls(direct_urls: list[str], input_file: Path | None) -> list[str]:
    urls: list[str] = []
    urls.extend(extract_urls("\n".join(direct_urls)))
    if input_file:
        urls.extend(extract_urls(input_file.read_text(encoding="utf-8")))

    deduped: list[str] = []
    seen: set[str] = set()
    for url in urls:
        if url not in seen:
            seen.add(url)
            deduped.append(url)
    return deduped


def extract_urls(text: str) -> list[str]:
    return URL_PATTERN.findall(text)


def slugify(value: str) -> str:
    clean = re.sub(r"[^0-9A-Za-z._-]+", "-", value).strip("-._")
    return clean[:80] or "item"


def ensure_ffmpeg() -> str:
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    if not Path(ffmpeg_exe).exists():
        raise RuntimeError("ffmpeg executable was not found.")
    return ffmpeg_exe


def build_ydl_options(output_template: str, cookies_from_browser: str | None) -> dict:
    options = {
        "outtmpl": output_template,
        "format": "bv*+ba/b",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "retries": 2,
    }
    if cookies_from_browser:
        options["cookiesfrombrowser"] = (cookies_from_browser,)
    return options


def download_video(url: str, work_dir: Path, cookies_from_browser: str | None) -> tuple[Path, dict]:
    output_template = str(work_dir / "video.%(ext)s")
    options = build_ydl_options(output_template, cookies_from_browser)
    with YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
        video_path = Path(ydl.prepare_filename(info))
        requested_downloads = info.get("requested_downloads") or []
        if requested_downloads:
            merged = requested_downloads[0].get("filepath")
            if merged:
                video_path = Path(merged)
        if not video_path.exists():
            candidates = sorted(work_dir.glob("video.*"))
            if not candidates:
                raise FileNotFoundError("Downloaded video file was not found.")
            video_path = candidates[0]
    return video_path, info


def extract_audio(video_path: Path, audio_path: Path, ffmpeg_exe: str) -> None:
    cmd = [
        ffmpeg_exe,
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        "16000",
        "-ac",
        "1",
        str(audio_path),
    ]
    completed = subprocess.run(cmd, capture_output=True, text=True)
    if completed.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {completed.stderr.strip()}")


def transcribe_audio(audio_path: Path, model_name: str, language: str | None) -> tuple[str, str | None, list[TranscribeSegment]]:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "faster-whisper is not installed in the project virtualenv. "
            "Run ./.venv/bin/python -m pip install -r douyin_transcriber/requirements.txt"
        ) from exc

    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    segments_iter, info = model.transcribe(str(audio_path), language=language, vad_filter=True)
    segments = [
        TranscribeSegment(start=segment.start, end=segment.end, text=segment.text.strip())
        for segment in segments_iter
        if segment.text.strip()
    ]
    transcript = "\n".join(segment.text for segment in segments)
    detected_language = getattr(info, "language", None)
    return transcript, detected_language, segments


def build_script_text(segments: list[TranscribeSegment]) -> str:
    cleaned_parts = [re.sub(r"\s+", " ", segment.text).strip() for segment in segments if segment.text.strip()]
    if not cleaned_parts:
        return ""

    text = "".join(cleaned_parts)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"([\u4e00-\u9fff])\s+([\u4e00-\u9fff])", r"\1\2", text)

    sentences = [part.strip() for part in re.split(r"(?<=[。！？!?])", text) if part.strip()]
    if not sentences:
        return text

    paragraphs: list[str] = []
    current: list[str] = []
    current_length = 0
    for sentence in sentences:
        current.append(sentence)
        current_length += len(sentence)
        if current_length >= 120:
            paragraphs.append("".join(current))
            current = []
            current_length = 0
    if current:
        paragraphs.append("".join(current))
    return "\n\n".join(paragraphs)


def write_outputs(result: TranscribeResult, info: dict) -> None:
    work_dir = Path(result.work_dir)
    transcript_path = work_dir / "transcript.txt"
    script_path = work_dir / "script.txt"
    json_path = work_dir / "result.json"
    source_path = work_dir / "source.json"

    transcript_path.write_text(result.transcript, encoding="utf-8")
    script_path.write_text(result.script, encoding="utf-8")
    json_path.write_text(
        json.dumps(
            {
                **asdict(result),
                "segments": [asdict(segment) for segment in result.segments],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    source_path.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")


def process_url(
    url: str,
    output_dir: Path,
    ffmpeg_exe: str,
    model_name: str,
    language: str | None,
    cookies_from_browser: str | None,
    keep_video: bool,
    keep_audio: bool,
) -> TranscribeResult:
    tmp_dir = output_dir / "_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    work_dir = tmp_dir / slugify(url)
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True)

    video_path: Path | None = None
    audio_path = work_dir / "audio.wav"
    try:
        video_path, info = download_video(url, work_dir, cookies_from_browser)
        extract_audio(video_path, audio_path, ffmpeg_exe)
        transcript, detected_language, segments = transcribe_audio(audio_path, model_name, language)
        script = build_script_text(segments)

        final_dir_name = slugify(info.get("id") or info.get("title") or url)
        final_dir = output_dir / final_dir_name
        if final_dir.exists():
            shutil.rmtree(final_dir)
        work_dir.rename(final_dir)
        work_dir = final_dir
        if video_path is not None:
            video_path = work_dir / video_path.name
        audio_path = work_dir / audio_path.name

        result = TranscribeResult(
            source_url=url,
            work_dir=str(work_dir.resolve()),
            title=info.get("title"),
            platform_id=info.get("id"),
            uploader=info.get("uploader"),
            description=info.get("description"),
            transcript=transcript,
            script=script,
            language=detected_language,
            duration=info.get("duration"),
            video_path=str(video_path.resolve()) if keep_video and video_path else None,
            audio_path=str(audio_path.resolve()) if keep_audio and audio_path.exists() else None,
            segments=segments,
        )
        if not keep_video and video_path and video_path.exists():
            video_path.unlink()
        if not keep_audio and audio_path.exists():
            audio_path.unlink()
        write_outputs(result, info)
        return result
    except Exception:
        raise


def summarize(results: Iterable[TranscribeResult]) -> str:
    lines = []
    for result in results:
        lines.append(f"- {result.title or result.platform_id or result.source_url}")
        lines.append(f"  {result.work_dir}")
    return "\n".join(lines)


def run_batch(
    urls: list[str],
    output_dir: Path,
    model_name: str,
    language: str | None,
    cookies_from_browser: str | None,
    keep_video: bool,
    keep_audio: bool,
) -> tuple[list[TranscribeResult], list[tuple[str, str]]]:
    ffmpeg_exe = ensure_ffmpeg()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    results: list[TranscribeResult] = []
    failures: list[tuple[str, str]] = []
    for url in urls:
        try:
            result = process_url(
                url=url,
                output_dir=output_dir,
                ffmpeg_exe=ffmpeg_exe,
                model_name=model_name,
                language=language,
                cookies_from_browser=cookies_from_browser,
                keep_video=keep_video,
                keep_audio=keep_audio,
            )
            results.append(result)
        except (DownloadError, RuntimeError, FileNotFoundError, subprocess.SubprocessError) as exc:
            failures.append((url, str(exc)))
    return results, failures


def main() -> int:
    args = parse_args()
    urls = load_urls(args.url, args.input)
    if not urls:
        print("No Douyin URLs were provided.", file=sys.stderr)
        return 2

    results, failures = run_batch(
        urls=urls,
        output_dir=args.output_dir,
        model_name=args.model,
        language=args.language,
        cookies_from_browser=args.cookies_from_browser,
        keep_video=args.keep_video,
        keep_audio=args.keep_audio,
    )

    for result in results:
        print(f"[ok] {result.source_url} -> {result.work_dir}")
    for url, reason in failures:
        print(f"[failed] {url}: {reason}", file=sys.stderr)

    if results:
        print("\nCompleted:")
        print(summarize(results))
    if failures:
        print("\nFailures:", file=sys.stderr)
        for url, reason in failures:
            print(f"- {url}: {reason}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
