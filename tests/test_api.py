from fastapi.testclient import TestClient

import app.main as main_module
from app.parser import ParsedVideo


class FakeResolver:
    def __init__(self, config):
        self.config = config

    async def parse(self, text):
        return ParsedVideo(
            title="AI睡前宵夜撒娇记",
            source_url="https://v.douyin.com/3Yik2RZIU8g/",
            video_url="https://video.example.test/a.mp4",
            cover_url=None,
            author="zhenzhen",
        )


def test_health_endpoint():
    client = TestClient(main_module.app)
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert "local_parser_available" in response.json()
    assert "browser_fallback_available" in response.json()
    assert "browser_fallback_enabled" in response.json()
    assert "fallback_parser_configured" in response.json()


def test_parse_endpoint_returns_normalized_result(monkeypatch):
    monkeypatch.setattr(main_module, "VideoResolver", FakeResolver)
    client = TestClient(main_module.app)

    response = client.post("/api/parse", json={"text": "https://v.douyin.com/3Yik2RZIU8g/"})

    assert response.status_code == 200
    assert response.json() == {
        "title": "AI睡前宵夜撒娇记",
        "source_url": "https://v.douyin.com/3Yik2RZIU8g/",
        "video_url": "https://video.example.test/a.mp4",
        "cover_url": None,
        "author": "zhenzhen",
    }


def test_download_rejects_invalid_url():
    client = TestClient(main_module.app)
    response = client.get("/api/download", params={"url": "not-a-url", "title": "x"})

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "INVALID_VIDEO_URL"


def test_video_download_headers_include_douyin_context():
    headers = main_module._video_download_headers()

    assert "Edg/" in headers["User-Agent"]
    assert headers["Referer"] == "https://www.douyin.com/"
    assert headers["Origin"] == "https://www.douyin.com"
