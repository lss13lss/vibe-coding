from pathlib import Path

from douyin_transcriber.cli import (
    TranscribeSegment,
    build_script_text,
    build_ydl_options,
    extract_urls,
    load_urls,
    slugify,
)


def test_extract_urls_from_mixed_text() -> None:
    text = "看这个 https://v.douyin.com/abc123/，还有 https://www.douyin.com/video/1"
    assert extract_urls(text) == [
        "https://v.douyin.com/abc123/",
        "https://www.douyin.com/video/1",
    ]


def test_load_urls_deduplicates(tmp_path: Path) -> None:
    input_file = tmp_path / "links.txt"
    input_file.write_text(
        "https://v.douyin.com/abc123/\nhttps://v.douyin.com/abc123/,https://v.douyin.com/xyz789/\n",
        encoding="utf-8",
    )
    urls = load_urls(["https://v.douyin.com/abc123/"], input_file)
    assert urls == [
        "https://v.douyin.com/abc123/",
        "https://v.douyin.com/xyz789/",
    ]


def test_slugify_keeps_safe_chars() -> None:
    assert slugify("抖音 标题 / hello?") == "hello"
    assert slugify("video_123-abc") == "video_123-abc"


def test_build_ydl_options_with_cookies() -> None:
    options = build_ydl_options("video.%(ext)s", "safari")
    assert options["cookiesfrombrowser"] == ("safari",)


def test_build_script_text_merges_segments_into_readable_paragraphs() -> None:
    segments = [
        TranscribeSegment(start=0, end=1, text="大家好，"),
        TranscribeSegment(start=1, end=2, text="今天聊一个问题。"),
        TranscribeSegment(start=2, end=3, text="为什么很多人开始用 AI 之后，"),
        TranscribeSegment(start=3, end=4, text="反而更焦虑了？"),
        TranscribeSegment(start=4, end=5, text="我后来发现，"),
        TranscribeSegment(start=5, end=6, text="表面上是工具变化，"),
        TranscribeSegment(start=6, end=7, text="底下其实是对未来的不确定。"),
    ]

    assert build_script_text(segments) == (
        "大家好，今天聊一个问题。为什么很多人开始用 AI 之后，反而更焦虑了？"
        "我后来发现，表面上是工具变化，底下其实是对未来的不确定。"
    )
