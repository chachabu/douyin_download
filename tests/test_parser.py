import asyncio
import json

import httpx
import pytest

from app.config import AppConfig
from app.errors import AppError
from app.parser import ParserClient, normalize_parser_payload


def test_normalize_parser_payload_handles_nested_response():
    payload = {
        "data": {
            "aweme_detail": {
                "desc": "AI睡前宵夜撒娇记",
                "author": {"nickname": "zhenzhen"},
                "video": {"play_addr": {"url_list": ["https://video.example.test/a.mp4"]}},
                "cover": {"url_list": ["https://image.example.test/a.jpg"]},
            }
        }
    }

    result = normalize_parser_payload(payload, "https://v.douyin.com/abc/")

    assert result.title == "AI睡前宵夜撒娇记"
    assert result.video_url == "https://video.example.test/a.mp4"
    assert result.cover_url == "https://image.example.test/a.jpg"
    assert result.author == "zhenzhen"


def test_normalize_parser_payload_requires_video_url():
    with pytest.raises(AppError) as exc:
        normalize_parser_payload({"data": {"title": "Only title"}}, "https://v.douyin.com/abc/")

    assert exc.value.code == "NO_VIDEO_URL"


def test_parser_client_posts_to_configured_parser():
    requests = []

    async def handler(request):
        requests.append(request)
        assert request.url == "https://parser.example.test/parse"
        assert request.headers["authorization"] == "Bearer secret"
        assert json.loads(request.content.decode("utf-8")) == {"url": "https://v.douyin.com/3Yik2RZIU8g/"}
        return httpx.Response(
            200,
            json={"data": {"title": "Parsed title", "video_url": "https://video.example.test/a.mp4"}},
        )

    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport)
    config = AppConfig(
        parser_api_url="https://parser.example.test/parse",
        parser_api_token="secret",
        request_timeout_seconds=5,
    )
    parser = ParserClient(config, client=client)

    result = asyncio.run(parser.parse("看看 https://v.douyin.com/3Yik2RZIU8g/"))
    asyncio.run(client.aclose())

    assert len(requests) == 1
    assert result.title == "Parsed title"
    assert result.video_url == "https://video.example.test/a.mp4"


def test_parser_client_rejects_missing_url():
    parser = ParserClient(AppConfig(parser_api_url="https://parser.example.test/parse"))

    with pytest.raises(AppError) as exc:
        asyncio.run(parser.parse("no link"))

    assert exc.value.code == "NO_DOUYIN_URL"
