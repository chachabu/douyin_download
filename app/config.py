import json
import os
from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.json"


@dataclass(frozen=True)
class AppConfig:
    parser_api_url: str = ""
    parser_api_token: str = ""
    parser_auth_header: str = "Authorization"
    parser_auth_scheme: str = "Bearer"
    parser_provider: str = "generic"
    parser_request_method: str = "POST"
    parser_url_field: str = "url"
    request_timeout_seconds: float = 20.0
    ytdlp_socket_timeout_seconds: float = 20.0
    ytdlp_cookies_from_browser: str = ""
    ytdlp_cookie_file: str = ""
    prefer_ytdlp_download: bool = True
    browser_fallback_enabled: bool = True
    browser_channel: str = "msedge"
    browser_headless: bool = False
    browser_timeout_seconds: float = 45.0

    @property
    def parser_configured(self):
        return bool(self.parser_api_url.strip())


def load_config(config_path=None):
    path_value = config_path or os.getenv("DOUYIN_TOOL_CONFIG") or DEFAULT_CONFIG_PATH
    path = Path(path_value)
    if not path.exists():
        return AppConfig()

    with path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)

    return AppConfig(
        parser_api_url=str(raw.get("parser_api_url", "")).strip(),
        parser_api_token=str(raw.get("parser_api_token", "")).strip(),
        parser_auth_header=str(raw.get("parser_auth_header", "Authorization")).strip() or "Authorization",
        parser_auth_scheme=str(raw.get("parser_auth_scheme", "Bearer")).strip(),
        parser_provider=str(raw.get("parser_provider", "generic")).strip() or "generic",
        parser_request_method=str(raw.get("parser_request_method", "POST")).strip().upper() or "POST",
        parser_url_field=str(raw.get("parser_url_field", "url")).strip() or "url",
        request_timeout_seconds=float(raw.get("request_timeout_seconds", 20)),
        ytdlp_socket_timeout_seconds=float(raw.get("ytdlp_socket_timeout_seconds", 20)),
        ytdlp_cookies_from_browser=str(raw.get("ytdlp_cookies_from_browser", "")).strip(),
        ytdlp_cookie_file=str(raw.get("ytdlp_cookie_file", "")).strip(),
        prefer_ytdlp_download=bool(raw.get("prefer_ytdlp_download", True)),
        browser_fallback_enabled=bool(raw.get("browser_fallback_enabled", True)),
        browser_channel=str(raw.get("browser_channel", "msedge")).strip() or "msedge",
        browser_headless=bool(raw.get("browser_headless", False)),
        browser_timeout_seconds=float(raw.get("browser_timeout_seconds", 45)),
    )
