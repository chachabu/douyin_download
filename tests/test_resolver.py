import asyncio

import pytest

import app.resolver as resolver_module
from app.config import AppConfig
from app.errors import AppError
from app.parser import ParsedVideo
from app.resolver import VideoResolver


class LocalSuccess:
    def __init__(self, config):
        self.config = config

    async def parse(self, text):
        return ParsedVideo("local", "https://v.douyin.com/a/", "https://video.example.test/local.mp4")


class LocalFailure:
    def __init__(self, config):
        self.config = config

    async def parse(self, text):
        raise AppError("YTDLP_PARSE_FAILED", "local failed", 502)


class FallbackSuccess:
    def __init__(self, config):
        self.config = config

    async def parse(self, text):
        return ParsedVideo("fallback", "https://v.douyin.com/a/", "https://video.example.test/fallback.mp4")


class BrowserSuccess:
    def __init__(self, config):
        self.config = config

    async def parse(self, text):
        return ParsedVideo("browser", "https://v.douyin.com/a/", "https://video.example.test/browser.mp4")


class BrowserFailure:
    def __init__(self, config):
        self.config = config

    async def parse(self, text):
        raise AppError("BROWSER_FALLBACK_FAILED", "browser failed", 502)


def test_resolver_prefers_local_parser(monkeypatch):
    monkeypatch.setattr(resolver_module, "LocalYtdlpClient", LocalSuccess)
    monkeypatch.setattr(resolver_module, "BrowserFallbackClient", BrowserSuccess)
    monkeypatch.setattr(resolver_module, "ParserClient", FallbackSuccess)

    result = asyncio.run(VideoResolver(AppConfig(parser_api_url="https://parser.example.test")).parse("text"))

    assert result.title == "local"


def test_resolver_falls_back_to_browser_before_parser(monkeypatch):
    monkeypatch.setattr(resolver_module, "LocalYtdlpClient", LocalFailure)
    monkeypatch.setattr(resolver_module, "BrowserFallbackClient", BrowserSuccess)
    monkeypatch.setattr(resolver_module, "ParserClient", FallbackSuccess)

    result = asyncio.run(VideoResolver(AppConfig(parser_api_url="https://parser.example.test")).parse("text"))

    assert result.title == "browser"


def test_resolver_falls_back_to_parser_after_browser(monkeypatch):
    monkeypatch.setattr(resolver_module, "LocalYtdlpClient", LocalFailure)
    monkeypatch.setattr(resolver_module, "BrowserFallbackClient", BrowserFailure)
    monkeypatch.setattr(resolver_module, "ParserClient", FallbackSuccess)

    result = asyncio.run(VideoResolver(AppConfig(parser_api_url="https://parser.example.test")).parse("text"))

    assert result.title == "fallback"


def test_resolver_raises_local_error_without_fallback(monkeypatch):
    monkeypatch.setattr(resolver_module, "LocalYtdlpClient", LocalFailure)

    with pytest.raises(AppError) as exc:
        asyncio.run(VideoResolver(AppConfig(browser_fallback_enabled=False)).parse("text"))

    assert exc.value.code == "YTDLP_PARSE_FAILED"
