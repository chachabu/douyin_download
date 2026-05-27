from http.cookiejar import Cookie

from app.browser_fallback import (
    _clean_title,
    _cookie_expires_to_unix_seconds,
    _is_placeholder_video_url,
    _looks_like_video_response,
    _to_playwright_cookie,
)


class FakeRequest:
    resource_type = "media"


class FakeResponse:
    def __init__(self, url, headers):
        self.url = url
        self.headers = headers
        self.request = FakeRequest()


def make_cookie(**overrides):
    values = {
        "version": 0,
        "name": "sessionid",
        "value": "redacted",
        "port": None,
        "port_specified": False,
        "domain": ".douyin.com",
        "domain_specified": True,
        "domain_initial_dot": True,
        "path": "/",
        "path_specified": True,
        "secure": True,
        "expires": 1893456000,
        "discard": False,
        "comment": None,
        "comment_url": None,
        "rest": {"HttpOnly": None},
        "rfc2109": False,
    }
    values.update(overrides)
    return Cookie(**values)


def test_to_playwright_cookie_maps_safe_metadata():
    result = _to_playwright_cookie(make_cookie())

    assert result["name"] == "sessionid"
    assert result["domain"] == ".douyin.com"
    assert result["secure"] is True
    assert result["httpOnly"] is True
    assert result["expires"] == 1893456000


def test_to_playwright_cookie_uses_minus_one_for_negative_expiry():
    result = _to_playwright_cookie(make_cookie(expires=-1))

    assert result["expires"] == -1


def test_cookie_expires_to_unix_seconds_converts_chrome_microseconds():
    assert _cookie_expires_to_unix_seconds(13458901838556572) == 1814428238


def test_looks_like_video_response_uses_content_type():
    response = FakeResponse("https://example.test/file", {"content-type": "video/mp4"})

    assert _looks_like_video_response(response) is True


def test_looks_like_video_response_ignores_douyin_placeholder():
    response = FakeResponse(
        "https://lf-douyin-pc-web.douyinstatic.com/obj/douyin-pc-web/uuu_265.mp4",
        {"content-type": "video/mp4"},
    )

    assert _looks_like_video_response(response) is False


def test_looks_like_video_response_uses_media_hints():
    response = FakeResponse(
        "https://example.test/tos-cn/video?x=1",
        {"content-type": "application/octet-stream", "content-range": "bytes 0-1/2"},
    )

    assert _looks_like_video_response(response) is True


def test_clean_title_removes_douyin_suffix():
    assert _clean_title("AI睡前宵夜撒娇记 - 抖音") == "AI睡前宵夜撒娇记"


def test_is_placeholder_video_url_detects_douyin_static_player_video():
    assert _is_placeholder_video_url("https://x/obj/douyin-pc-web/uuu_265.mp4") is True
