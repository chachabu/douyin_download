import asyncio
import shutil
import tempfile
from pathlib import Path

from app.errors import AppError
from app.local_ytdlp import _parse_cookies_from_browser
from app.parser import ParsedVideo
from app.utils import extract_douyin_url, extract_title_hint, is_http_url


VIDEO_URL_HINTS = (
    ".mp4",
    ".m4v",
    "mime_type=video",
    "mime_type%3Dvideo",
    "video_id=",
    "aweme/v1/play",
    "tos-cn",
    "douyinvod",
)
CHROME_EPOCH_OFFSET_SECONDS = 11644473600


def is_playwright_available():
    try:
        import playwright.async_api  # noqa: F401
    except ImportError:
        return False
    return True


class BrowserFallbackClient:
    def __init__(self, config):
        self.config = config

    async def parse(self, text):
        source_url = extract_douyin_url(text)
        if not source_url:
            raise AppError("NO_DOUYIN_URL", "没有识别到抖音链接。")
        title_hint = extract_title_hint(text)
        capture = await self._capture(source_url, title_hint=title_hint)
        return capture.parsed

    async def _capture(self, source_url, title_hint=None):
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            raise AppError("PLAYWRIGHT_NOT_INSTALLED", "Playwright 未安装，请先安装依赖。", 500)

        user_data_dir = Path(tempfile.mkdtemp(prefix="douyin-edge-profile-"))
        capture_state = _CaptureState(
            source_url=source_url,
            title_hint=title_hint,
        )
        tasks = set()

        try:
            async with async_playwright() as playwright:
                context = await playwright.chromium.launch_persistent_context(
                    user_data_dir=str(user_data_dir),
                    channel=self.config.browser_channel,
                    headless=self.config.browser_headless,
                    viewport={"width": 1280, "height": 860},
                    locale="zh-CN",
                    args=["--disable-blink-features=AutomationControlled"],
                )
                try:
                    await self._add_cookies(context)
                    page = await context.new_page()

                    def on_response(response):
                        task = asyncio.create_task(capture_state.process_response(response))
                        tasks.add(task)
                        task.add_done_callback(tasks.discard)

                    page.on("response", on_response)
                    await page.goto(
                        source_url,
                        wait_until="domcontentloaded",
                        timeout=self.config.browser_timeout_seconds * 1000,
                    )
                    await _nudge_video_playback(page)

                    deadline = asyncio.get_event_loop().time() + self.config.browser_timeout_seconds
                    while asyncio.get_event_loop().time() < deadline:
                        await capture_state.update_from_page(page)
                        if capture_state.done:
                            break
                        await _nudge_video_playback(page)
                        await page.wait_for_timeout(800)

                    if tasks:
                        _, pending = await asyncio.wait(tasks, timeout=2)
                        for task in pending:
                            task.cancel()
                    await capture_state.update_from_page(page)
                finally:
                    await context.close()
        except AppError:
            raise
        except Exception as exc:
            raise AppError("BROWSER_FALLBACK_FAILED", "Edge fallback 失败：%s" % _clean_error(exc), 502)
        finally:
            shutil.rmtree(str(user_data_dir), ignore_errors=True)

        if not capture_state.video_url:
            raise AppError("BROWSER_NO_VIDEO", "Edge fallback 没有捕获到视频媒体地址。", 502)

        return capture_state.to_result()

    async def _add_cookies(self, context):
        cookies = await asyncio.get_event_loop().run_in_executor(None, self._load_playwright_cookies)
        if cookies:
            await context.add_cookies(cookies)

    def _load_playwright_cookies(self):
        browser_spec = self.config.ytdlp_cookies_from_browser
        cookie_file = self.config.ytdlp_cookie_file
        if not browser_spec and not cookie_file:
            return []

        try:
            from yt_dlp.cookies import load_cookies
            from yt_dlp.YoutubeDL import YoutubeDL
        except ImportError:
            return []

        with YoutubeDL({"quiet": True, "no_warnings": True}) as ydl:
            cookie_jar = load_cookies(cookie_file or None, _parse_cookies_from_browser(browser_spec), ydl)

        return [_to_playwright_cookie(cookie) for cookie in cookie_jar if cookie.value]


class _CaptureResult:
    def __init__(self, parsed):
        self.parsed = parsed


class _CaptureState:
    def __init__(self, source_url, title_hint):
        self.source_url = source_url
        self.title = title_hint or "douyin-video"
        self.cover_url = None
        self.author = None
        self.video_url = None

    @property
    def done(self):
        return bool(self.video_url)

    async def process_response(self, response):
        if self.done:
            return

        if not _looks_like_video_response(response):
            return

        self.video_url = response.url

    async def update_from_page(self, page):
        try:
            state = await page.evaluate(
                """() => {
                  const pick = (selector, attr = "content") => {
                    const el = document.querySelector(selector);
                    return el ? (el.getAttribute(attr) || "").trim() : "";
                  };
                  const srcs = Array.from(document.querySelectorAll("video"))
                    .flatMap(v => [v.currentSrc || "", v.src || ""])
                    .filter(Boolean);
                  const isPlaceholder = src => src.includes("douyin-pc-web/uuu_");
                  const videoUrl =
                    srcs.find(src => (src.includes("douyinvod") || src.includes("__vid=")) && !isPlaceholder(src)) ||
                    srcs.find(src => !isPlaceholder(src)) ||
                    "";
                  const title =
                    pick('meta[property="og:title"]') ||
                    document.title ||
                    pick('meta[name="description"]') ||
                    "";
                  return {
                    title,
                    cover: pick('meta[property="og:image"]'),
                    videoUrl,
                  };
                }"""
            )
        except Exception:
            return

        title = _clean_title(state.get("title"))
        if title:
            self.title = title
        if is_http_url(state.get("cover")):
            self.cover_url = state.get("cover")
        if is_http_url(state.get("videoUrl")):
            self.video_url = state.get("videoUrl")

    def to_result(self):
        return _CaptureResult(
            parsed=ParsedVideo(
                title=self.title or "douyin-video",
                source_url=self.source_url,
                video_url=self.video_url,
                cover_url=self.cover_url,
                author=self.author,
            )
        )


async def _nudge_video_playback(page):
    try:
        await page.evaluate(
            """() => {
              for (const video of document.querySelectorAll("video")) {
                video.muted = true;
                video.playsInline = true;
                const playResult = video.play();
                if (playResult && playResult.catch) playResult.catch(() => {});
              }
            }"""
        )
    except Exception:
        pass


def _looks_like_video_response(response):
    try:
        headers = response.headers
        content_type = (headers.get("content-type") or "").lower()
        content_range = headers.get("content-range") or ""
        resource_type = response.request.resource_type
        url = response.url.lower()
    except Exception:
        return False

    if _is_placeholder_video_url(url):
        return False
    if "video" in content_type:
        return True
    if resource_type == "media" and ("bytes" in content_range.lower() or any(hint in url for hint in VIDEO_URL_HINTS)):
        return True
    if "application/octet-stream" in content_type and any(hint in url for hint in VIDEO_URL_HINTS):
        return True
    return False


def _is_placeholder_video_url(url):
    url = (url or "").lower()
    return "douyin-pc-web/uuu_" in url or "/obj/douyin-pc-web/uuu_" in url


def _to_playwright_cookie(cookie):
    result = {
        "name": cookie.name,
        "value": cookie.value,
        "domain": cookie.domain,
        "path": cookie.path or "/",
        "secure": bool(cookie.secure),
        "httpOnly": cookie.has_nonstandard_attr("HttpOnly") or cookie.has_nonstandard_attr("HTTPOnly"),
    }
    if cookie.expires:
        expires = _cookie_expires_to_unix_seconds(cookie.expires)
        result["expires"] = expires if expires > 0 else -1
    return result


def _cookie_expires_to_unix_seconds(expires):
    expires = int(expires)
    if expires > 10**12:
        return int(expires / 1_000_000 - CHROME_EPOCH_OFFSET_SECONDS)
    return expires


def _clean_title(title):
    title = (title or "").strip()
    for suffix in (" - 抖音", "_抖音", " | 抖音"):
        if title.endswith(suffix):
            title = title[: -len(suffix)].strip()
    return title


def _clean_error(exc):
    message = str(exc).strip()
    if not message:
        return exc.__class__.__name__
    return message.splitlines()[-1][:240]
