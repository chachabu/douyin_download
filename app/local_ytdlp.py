import asyncio
import shutil
import tempfile
from pathlib import Path

from app.errors import AppError
from app.parser import ParsedVideo
from app.utils import extract_douyin_url, extract_title_hint, is_http_url, sanitize_filename


def is_ytdlp_available():
    try:
        import yt_dlp  # noqa: F401
    except ImportError:
        return False
    return True


class LocalYtdlpClient:
    def __init__(self, config):
        self.config = config

    async def parse(self, text):
        source_url = extract_douyin_url(text)
        if not source_url:
            raise AppError("NO_DOUYIN_URL", "没有识别到抖音链接。")

        info = await _run_blocking(self._extract_info, source_url)
        return normalize_ytdlp_info(info, source_url, extract_title_hint(text))

    async def download_to_temp(self, source_url, title):
        if not is_http_url(source_url):
            raise AppError("INVALID_SOURCE_URL", "原始视频链接无效。")

        temp_dir = Path(tempfile.mkdtemp(prefix="douyin-video-tool-"))
        try:
            file_path = await _run_blocking(self._download, source_url, title, temp_dir)
        except Exception:
            shutil.rmtree(str(temp_dir), ignore_errors=True)
            raise
        return file_path, temp_dir

    def _extract_info(self, source_url):
        try:
            import yt_dlp
        except ImportError:
            raise AppError("YTDLP_NOT_INSTALLED", "本地 yt-dlp 未安装，请先安装依赖。", 500)

        options = self._base_options()
        options.update({
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "noplaylist": True,
            "socket_timeout": self.config.ytdlp_socket_timeout_seconds,
        })
        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                return ydl.extract_info(source_url, download=False)
        except Exception as exc:
            raise AppError("YTDLP_PARSE_FAILED", "本地 yt-dlp 解析失败：%s" % _clean_error(exc), 502)

    def _download(self, source_url, title, temp_dir):
        try:
            import yt_dlp
        except ImportError:
            raise AppError("YTDLP_NOT_INSTALLED", "本地 yt-dlp 未安装，请先安装依赖。", 500)

        downloaded_files = []

        def progress_hook(data):
            if data.get("status") == "finished" and data.get("filename"):
                downloaded_files.append(Path(data["filename"]))

        output_template = str(temp_dir / (sanitize_filename(title) + ".%(ext)s"))
        options = self._base_options()
        options.update({
            "format": "best[ext=mp4]/best",
            "merge_output_format": "mp4",
            "outtmpl": output_template,
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "socket_timeout": self.config.ytdlp_socket_timeout_seconds,
            "progress_hooks": [progress_hook],
        })

        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                info = ydl.extract_info(source_url, download=True)
        except Exception as exc:
            raise AppError("YTDLP_DOWNLOAD_FAILED", "本地 yt-dlp 下载失败：%s" % _clean_error(exc), 502)

        candidates = [path for path in downloaded_files if path.exists()]
        if not candidates:
            candidates.extend(path for path in temp_dir.iterdir() if path.is_file())
        if not candidates and info:
            prepared = Path(yt_dlp.YoutubeDL(options).prepare_filename(info))
            if prepared.exists():
                candidates.append(prepared)

        if not candidates:
            raise AppError("YTDLP_NO_DOWNLOAD_FILE", "本地下载完成后没有找到视频文件。", 502)

        return candidates[0]

    def _base_options(self):
        options = {}
        if self.config.ytdlp_cookie_file:
            options["cookiefile"] = self.config.ytdlp_cookie_file
        if self.config.ytdlp_cookies_from_browser:
            options["cookiesfrombrowser"] = _parse_cookies_from_browser(self.config.ytdlp_cookies_from_browser)
        return options


def normalize_ytdlp_info(info, source_url, fallback_title=None):
    if not isinstance(info, dict):
        raise AppError("YTDLP_UNSUPPORTED_RESPONSE", "本地 yt-dlp 返回结构不支持。", 502)

    if isinstance(info.get("entries"), list) and info["entries"]:
        info = info["entries"][0]

    video_url = _select_video_url(info)
    if not video_url:
        raise AppError("YTDLP_NO_VIDEO_URL", "本地 yt-dlp 没有返回可下载视频地址。", 502)

    title = info.get("title") or info.get("fulltitle") or info.get("description") or fallback_title or "douyin-video"
    author = info.get("uploader") or info.get("creator") or info.get("channel") or info.get("uploader_id")
    cover_url = info.get("thumbnail")

    return ParsedVideo(
        title=str(title).strip() or "douyin-video",
        source_url=source_url,
        video_url=video_url,
        cover_url=cover_url if is_http_url(cover_url) else None,
        author=str(author).strip() if author else None,
    )


def _select_video_url(info):
    direct_url = info.get("url")
    if is_http_url(direct_url):
        return direct_url

    formats = info.get("formats") or []
    candidates = []
    for item in formats:
        url = item.get("url")
        if not is_http_url(url):
            continue
        score = 0
        if item.get("ext") == "mp4":
            score += 1000
        if item.get("vcodec") and item.get("vcodec") != "none":
            score += 500
        score += int(item.get("height") or 0)
        score += int(item.get("tbr") or 0)
        candidates.append((score, url))

    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


async def _run_blocking(func, *args):
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, func, *args)


def _clean_error(exc):
    message = str(exc).strip()
    if not message:
        return exc.__class__.__name__
    if "Fresh cookies" in message:
        return (
            "抖音需要新鲜浏览器 cookies。请在 config.json 设置 ytdlp_cookies_from_browser "
            "为 safari/chrome/edge/firefox，或设置 ytdlp_cookie_file。"
        )
    return message.splitlines()[-1][:240]


def _parse_cookies_from_browser(value):
    value = value.strip()
    if not value:
        return None

    container = None
    if "::" in value:
        value, container = value.split("::", 1)

    profile = None
    if ":" in value:
        value, profile = value.split(":", 1)

    keyring = None
    if "+" in value:
        browser, keyring = value.split("+", 1)
    else:
        browser = value

    parts = [browser.strip().lower()]
    if profile is not None or keyring is not None or container is not None:
        parts.append(profile.strip() if profile else None)
        parts.append(keyring.strip().upper() if keyring else None)
        parts.append(container.strip() if container else None)
    return tuple(parts)
