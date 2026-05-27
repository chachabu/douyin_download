from dataclasses import dataclass

import httpx

from app.config import AppConfig
from app.errors import AppError
from app.utils import extract_douyin_url, extract_title_hint, is_http_url


TITLE_KEYS = {"title", "desc", "description", "caption", "text"}
VIDEO_URL_KEYS = {
    "video_url",
    "no_watermark_url",
    "nowatermark_url",
    "no_watermark",
    "nwm_video_url",
    "play_url",
    "play",
    "hdplay",
    "download_url",
    "url_list",
    "url",
}
COVER_KEYS = {"cover_url", "cover", "origin_cover", "dynamic_cover", "thumbnail"}
AUTHOR_KEYS = {"author", "nickname", "author_name", "unique_id", "username"}


@dataclass(frozen=True)
class ParsedVideo:
    title: str
    source_url: str
    video_url: str
    cover_url: str = None
    author: str = None


class ParserClient:
    def __init__(self, config, client=None):
        self.config = config
        self.client = client

    async def parse(self, text):
        source_url = extract_douyin_url(text)
        if not source_url:
            raise AppError("NO_DOUYIN_URL", "没有识别到抖音链接。")
        if not self.config.parser_configured:
            raise AppError("PARSER_NOT_CONFIGURED", "解析接口未配置，请先复制 config.example.json 为 config.json 并填写接口。", 500)

        payload = await self._request_parser(source_url)
        title_hint = extract_title_hint(text)
        return normalize_parser_payload(payload, source_url=source_url, fallback_title=title_hint)

    async def _request_parser(self, source_url):
        timeout = httpx.Timeout(self.config.request_timeout_seconds)
        owns_client = self.client is None
        client = self.client or httpx.AsyncClient(timeout=timeout, follow_redirects=True)
        try:
            headers = self._headers()
            method = self.config.parser_request_method.upper()
            if method == "GET":
                response = await client.get(
                    self.config.parser_api_url,
                    params={self.config.parser_url_field: source_url},
                    headers=headers,
                )
            else:
                response = await client.post(
                    self.config.parser_api_url,
                    json={self.config.parser_url_field: source_url},
                    headers=headers,
                )
            response.raise_for_status()
            try:
                return response.json()
            except ValueError:
                raise AppError("PARSER_BAD_JSON", "解析接口没有返回有效 JSON。", 502)
        except httpx.TimeoutException:
            raise AppError("PARSER_TIMEOUT", "解析接口请求超时。", 504)
        except httpx.HTTPStatusError as exc:
            raise AppError("PARSER_HTTP_ERROR", "解析接口返回错误状态：%s。" % exc.response.status_code, 502)
        except httpx.RequestError:
            raise AppError("PARSER_REQUEST_FAILED", "解析接口请求失败。", 502)
        finally:
            if owns_client:
                await client.aclose()

    def _headers(self):
        headers = {
            "Accept": "application/json",
            "User-Agent": "douyin-video-tool/1.0",
        }
        token = self.config.parser_api_token.strip()
        if token:
            value = token
            if self.config.parser_auth_scheme:
                value = "%s %s" % (self.config.parser_auth_scheme, token)
            headers[self.config.parser_auth_header] = value
        return headers


def normalize_parser_payload(payload, source_url, fallback_title=None):
    if not isinstance(payload, (dict, list)):
        raise AppError("PARSER_UNSUPPORTED_RESPONSE", "解析接口返回结构不支持。", 502)

    video_url = _find_first_url(payload, VIDEO_URL_KEYS)
    if not video_url:
        raise AppError("NO_VIDEO_URL", "解析结果里没有无水印视频地址。", 502)

    title = _find_first_string(payload, TITLE_KEYS) or fallback_title or "douyin-video"
    cover_url = _find_first_url(payload, COVER_KEYS)
    author = _find_author(payload)

    return ParsedVideo(
        title=title.strip() or "douyin-video",
        source_url=source_url,
        video_url=video_url,
        cover_url=cover_url,
        author=author,
    )


def _find_author(payload):
    author_value = _find_first_string(payload, AUTHOR_KEYS)
    if author_value:
        return author_value
    if isinstance(payload, dict):
        for key, value in payload.items():
            if key.lower() == "author" and isinstance(value, dict):
                nested = _find_first_string(value, AUTHOR_KEYS)
                if nested:
                    return nested
    return None


def _find_first_string(payload, keys):
    if isinstance(payload, dict):
        for key, value in payload.items():
            key_lower = str(key).lower()
            if key_lower in keys and isinstance(value, str) and value.strip():
                return value.strip()
            if isinstance(value, (dict, list)):
                found = _find_first_string(value, keys)
                if found:
                    return found
    elif isinstance(payload, list):
        for item in payload:
            found = _find_first_string(item, keys)
            if found:
                return found
    return None


def _find_first_url(payload, keys):
    if isinstance(payload, dict):
        for key, value in payload.items():
            key_lower = str(key).lower()
            if key_lower in keys:
                found = _coerce_url(value)
                if found:
                    return found
            if isinstance(value, (dict, list)):
                found = _find_first_url(value, keys)
                if found:
                    return found
    elif isinstance(payload, list):
        for item in payload:
            found = _find_first_url(item, keys)
            if found:
                return found
    return None


def _coerce_url(value):
    if isinstance(value, str):
        candidate = _normalize_url(value)
        return candidate if is_http_url(candidate) else None
    if isinstance(value, list):
        for item in value:
            candidate = _coerce_url(item)
            if candidate:
                return candidate
    if isinstance(value, dict):
        return _find_first_url(value, VIDEO_URL_KEYS | COVER_KEYS)
    return None


def _normalize_url(value):
    value = value.strip()
    if value.startswith("//"):
        return "https:" + value
    return value


def build_parser_client(config=None, client=None):
    return ParserClient(config or AppConfig(), client=client)
