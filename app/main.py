from pathlib import Path
import shutil
from urllib.parse import quote

import httpx
from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.background import BackgroundTask

from app.config import load_config
from app.errors import AppError, http_error
from app.browser_fallback import BrowserFallbackClient, is_playwright_available
from app.local_ytdlp import LocalYtdlpClient, is_ytdlp_available
from app.resolver import VideoResolver
from app.utils import is_http_url, sanitize_filename


STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="Douyin Video Tool")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class ParseRequest(BaseModel):
    text: str


@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health():
    config = load_config()
    return {
        "ok": True,
        "local_parser_available": is_ytdlp_available(),
        "browser_fallback_available": is_playwright_available(),
        "browser_fallback_enabled": config.browser_fallback_enabled,
        "fallback_parser_configured": config.parser_configured,
    }


@app.post("/api/parse")
async def parse_video(request: ParseRequest):
    config = load_config()
    resolver = VideoResolver(config)
    try:
        parsed = await resolver.parse(request.text)
    except AppError as exc:
        raise http_error(exc)
    return {
        "title": parsed.title,
        "source_url": parsed.source_url,
        "video_url": parsed.video_url,
        "cover_url": parsed.cover_url,
        "author": parsed.author,
    }


@app.get("/api/download")
async def download(
    url: str = Query(None),
    source_url: str = Query(None),
    title: str = Query("douyin-video"),
):
    config = load_config()
    if source_url and config.prefer_ytdlp_download:
        try:
            file_path, temp_dir = await LocalYtdlpClient(config).download_to_temp(source_url, title)
            filename = sanitize_filename(title) + file_path.suffix
            return FileResponse(
                str(file_path),
                media_type="video/mp4",
                filename=filename,
                background=BackgroundTask(shutil.rmtree, str(temp_dir), ignore_errors=True),
            )
        except AppError as exc:
            if not url:
                raise http_error(exc)

    if not is_http_url(url):
        raise http_error(AppError("INVALID_VIDEO_URL", "视频下载地址无效。"))

    filename = sanitize_filename(title) + ".mp4"
    quoted_filename = quote(filename)
    headers = {
        "Content-Disposition": "attachment; filename=\"douyin-video.mp4\"; filename*=UTF-8''%s" % quoted_filename
    }

    timeout = httpx.Timeout(30.0, read=120.0)
    client = httpx.AsyncClient(timeout=timeout, follow_redirects=True)
    try:
        request = client.build_request("GET", url, headers=_video_download_headers())
        response = await client.send(request, stream=True)
        response.raise_for_status()
    except httpx.TimeoutException:
        await client.aclose()
        raise http_error(AppError("DOWNLOAD_TIMEOUT", "视频下载请求超时。", 504))
    except httpx.HTTPStatusError as exc:
        await client.aclose()
        raise http_error(AppError("DOWNLOAD_HTTP_ERROR", "视频下载地址返回错误状态：%s。" % exc.response.status_code, 502))
    except httpx.RequestError:
        await client.aclose()
        raise http_error(AppError("DOWNLOAD_REQUEST_FAILED", "视频下载请求失败。", 502))

    async def stream_video():
        try:
            async for chunk in response.aiter_bytes():
                if chunk:
                    yield chunk
        finally:
            await response.aclose()
            await client.aclose()

    media_type = response.headers.get("content-type") or "video/mp4"
    return StreamingResponse(stream_video(), media_type=media_type, headers=headers)


def main():
    import uvicorn

    host = "127.0.0.1"
    port = 8000
    print("Douyin Video Tool: http://%s:%s" % (host, port))
    uvicorn.run("app.main:app", host=host, port=port, reload=False)


def _video_download_headers():
    return {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/125.0.0.0 Safari/537.36 Edg/125.0.0.0"
        ),
        "Referer": "https://www.douyin.com/",
        "Origin": "https://www.douyin.com",
        "Accept": "*/*",
    }


if __name__ == "__main__":
    main()
