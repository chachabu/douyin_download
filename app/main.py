from pathlib import Path
from urllib.parse import quote

import httpx
from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.config import load_config
from app.errors import AppError, http_error
from app.parser import ParserClient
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
    return {"ok": True, "parser_configured": config.parser_configured}


@app.post("/api/parse")
async def parse_video(request: ParseRequest):
    config = load_config()
    parser = ParserClient(config)
    try:
        parsed = await parser.parse(request.text)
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
async def download(url: str = Query(...), title: str = Query("douyin-video")):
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
        request = client.build_request("GET", url, headers={"User-Agent": "douyin-video-tool/1.0"})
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


if __name__ == "__main__":
    main()
