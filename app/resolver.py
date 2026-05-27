from app.errors import AppError
from app.browser_fallback import BrowserFallbackClient
from app.local_ytdlp import LocalYtdlpClient
from app.parser import ParserClient


class VideoResolver:
    def __init__(self, config):
        self.config = config

    async def parse(self, text):
        local_error = None
        try:
            return await LocalYtdlpClient(self.config).parse(text)
        except AppError as exc:
            local_error = exc

        browser_error = None
        if self.config.browser_fallback_enabled:
            try:
                return await BrowserFallbackClient(self.config).parse(text)
            except AppError as exc:
                browser_error = exc

        if self.config.parser_configured:
            try:
                return await ParserClient(self.config).parse(text)
            except AppError:
                raise

        raise browser_error or local_error or AppError("PARSE_FAILED", "视频解析失败。", 502)
