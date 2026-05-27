import pytest

from app.errors import AppError
from app.local_ytdlp import _clean_error, _parse_cookies_from_browser, normalize_ytdlp_info


def test_normalize_ytdlp_info_uses_direct_url():
    info = {
        "title": "Parsed title",
        "url": "https://video.example.test/direct.mp4",
        "thumbnail": "https://image.example.test/cover.jpg",
        "uploader": "zhenzhen",
    }

    result = normalize_ytdlp_info(info, "https://v.douyin.com/abc/", "fallback")

    assert result.title == "Parsed title"
    assert result.video_url == "https://video.example.test/direct.mp4"
    assert result.cover_url == "https://image.example.test/cover.jpg"
    assert result.author == "zhenzhen"


def test_normalize_ytdlp_info_selects_best_mp4_format():
    info = {
        "title": "",
        "formats": [
            {"url": "https://video.example.test/low.webm", "ext": "webm", "height": 360, "vcodec": "vp9"},
            {"url": "https://video.example.test/high.mp4", "ext": "mp4", "height": 720, "vcodec": "h264"},
        ],
    }

    result = normalize_ytdlp_info(info, "https://v.douyin.com/abc/", "标题提示")

    assert result.title == "标题提示"
    assert result.video_url == "https://video.example.test/high.mp4"


def test_normalize_ytdlp_info_requires_video_url():
    with pytest.raises(AppError) as exc:
        normalize_ytdlp_info({"title": "No video"}, "https://v.douyin.com/abc/")

    assert exc.value.code == "YTDLP_NO_VIDEO_URL"


def test_parse_cookies_from_browser_supports_browser_only():
    assert _parse_cookies_from_browser("safari") == ("safari",)


def test_parse_cookies_from_browser_supports_profile_and_container():
    assert _parse_cookies_from_browser("firefox:default::work") == ("firefox", "default", None, "work")


def test_clean_error_explains_fresh_cookies():
    message = _clean_error(Exception("ERROR: Fresh cookies (not necessarily logged in) are needed"))

    assert "config.json" in message
    assert "ytdlp_cookies_from_browser" in message
