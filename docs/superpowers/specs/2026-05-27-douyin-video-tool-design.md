# Douyin Video Tool Design

Date: 2026-05-27

## Goal

Build a local browser-based tool for downloading no-watermark Douyin videos and copying video titles from Douyin share text or links.

The first version focuses on one video at a time:

1. Paste a Douyin share text or URL.
2. Parse the video title and no-watermark video URL through local `yt-dlp`.
3. Copy the title.
4. Download the video as an `.mp4` file.

## Scope

In scope:

- Local web app opened in a browser.
- Python FastAPI backend.
- Focused single-page UI.
- Support for full Douyin share text such as:
  - `3.35 复制打开抖音，看看【zhenzhen的作品】# AI睡前宵夜撒娇记 # 随变app # 萌萌可... https://v.douyin.com/3Yik2RZIU8g/ :1pm 11/30 X@Z.MJ Qkc:/`
- Extract the first Douyin URL from pasted text.
- Use local `yt-dlp` as the default parser and downloader.
- Use local Edge/Playwright as a browser fallback when yt-dlp is blocked by Douyin web verification.
- Optionally call a configured third-party parser API as fallback.
- Return normalized metadata to the frontend.
- Proxy video downloads through the backend so the browser receives a usable attachment.
- Keep private fallback parser tokens in local config, not in source code or docs.

Out of scope for the first version:

- Batch downloads.
- Download history.
- Account login.
- Private, paid, restricted, or access-controlled videos.
- CAPTCHA, login wall, DRM, or access-control bypassing.
- Mobile app packaging or desktop packaging.

## User Experience

The first screen is a workbench, not a landing page.

The page contains:

- App title and compact service status.
- A large input box for Douyin share text or direct URLs.
- A primary "Parse Video" button.
- A result area shown after parsing.

On parse success, the result area shows:

- Video title.
- Original Douyin URL.
- Optional cover image if the parser returns one.
- Optional author if the parser returns one.
- "Copy Title" button.
- "Download Video" button.

Interaction behavior:

- Pasting full share text automatically allows the backend to extract the first Douyin URL.
- While parsing, the parse button is disabled and the page shows a loading state.
- Copy uses the browser Clipboard API.
- If clipboard access fails, the UI displays a clear manual-copy fallback message.
- Download filename defaults to a sanitized version of the title, ending in `.mp4`.
- If no title is available, the fallback filename is `douyin-video.mp4`.

## Architecture

The project is an independent local app under `douyin_video_tool/`.

Components:

- Frontend single-page app:
  - Collects pasted text.
  - Calls backend parse API.
  - Shows result state and errors.
  - Triggers copy and download actions.
- FastAPI backend:
  - Serves the frontend.
  - Extracts Douyin URLs from pasted text.
  - Calls local `yt-dlp` first.
  - Falls back to Edge/Playwright browser capture if local yt-dlp parsing fails.
  - Falls back to the configured third-party parser if browser fallback fails and fallback is configured.
  - Normalizes parser responses.
  - Downloads videos through local `yt-dlp` first, then direct URL proxying of the media URL found by Edge/Playwright.
- Configuration:
  - `config.example.json` documents optional fallback parser fields and local yt-dlp settings.
  - Local `config.json` stores real fallback parser endpoint and optional token.
  - `config.json` must be ignored by git.

## API Design

### `GET /api/health`

Returns basic service status.

Example response:

```json
{
  "ok": true
}
```

### `POST /api/parse`

Request:

```json
{
  "text": "3.35 复制打开抖音，看看【zhenzhen的作品】... https://v.douyin.com/3Yik2RZIU8g/"
}
```

Backend behavior:

1. Extract the first Douyin URL from `text`.
2. Reject the request if no Douyin URL is found.
3. Call local `yt-dlp`.
4. If local parsing fails, launch the configured Edge/Playwright fallback and capture page media responses.
5. If browser fallback fails and fallback parser config exists, call the configured third-party parser.
6. Normalize the parser response.

Success response:

```json
{
  "title": "AI睡前宵夜撒娇记",
  "source_url": "https://v.douyin.com/3Yik2RZIU8g/",
  "video_url": "https://example.invalid/video.mp4",
  "cover_url": null,
  "author": "zhenzhen"
}
```

The exact title, author, cover URL, and video URL depend on the local `yt-dlp` extractor or fallback parser response.

### `GET /api/download`

Query parameters:

- `source_url`: original Douyin URL returned by `/api/parse`.
- `url`: no-watermark video URL returned by `/api/parse`, used as direct fallback.
- `title`: optional title used for the download filename.

Backend behavior:

1. Prefer local `yt-dlp` download from `source_url`.
2. Return the downloaded temporary file to the browser.
3. If local download fails and `url` is available, proxy the direct video URL.
4. Set `Content-Disposition` so the browser downloads an `.mp4` file.
5. Sanitize the filename to avoid illegal path characters.

## Error Handling

Expected user-facing errors:

- No Douyin URL found in the pasted text.
- Local `yt-dlp` is not installed.
- Local `yt-dlp` parse or download failed.
- Local `yt-dlp` returned no no-watermark video URL.
- Playwright is not installed.
- Edge/Playwright fallback failed.
- Edge/Playwright fallback captured no video media URL.
- Fallback parser endpoint is not configured when fallback is needed.
- Fallback parser request timed out.
- Fallback parser returned an unsupported response.
- Fallback parser returned no no-watermark video URL.
- Video download request failed.
- Video download response is empty or not reachable.
- Clipboard copy failed.

Backend errors should use stable error codes and concise messages. The frontend should show friendly text and keep the original input intact so the user can retry.

## Configuration

`config.example.json` will include optional fallback parser and yt-dlp settings:

```json
{
  "parser_api_url": "",
  "parser_api_token": "",
  "parser_auth_header": "Authorization",
  "parser_auth_scheme": "Bearer",
  "parser_provider": "generic",
  "parser_request_method": "POST",
  "parser_url_field": "url",
  "request_timeout_seconds": 20,
  "ytdlp_socket_timeout_seconds": 20,
  "ytdlp_cookies_from_browser": "",
  "ytdlp_cookie_file": "",
  "prefer_ytdlp_download": true,
  "browser_fallback_enabled": true,
  "browser_channel": "msedge",
  "browser_headless": false,
  "browser_timeout_seconds": 45
}
```

`config.json` is optional and local-only. It must not be committed.

The local `yt-dlp` client, Edge/Playwright fallback, and fallback parser adapter should be isolated behind a resolver so future changes do not affect frontend code.

Browser cookies are opt-in only. If Douyin requires fresh cookies, users may set `ytdlp_cookies_from_browser` or `ytdlp_cookie_file` in local `config.json`; the tool must not read browser cookies by default.

The browser fallback must create a temporary browser profile and inject explicitly configured cookies. It must not modify the user's default Edge profile or parse Chromium cache files directly.

## Testing

Focused tests for the first version:

- Extract Douyin URL from full share text.
- Reject text with no Douyin URL.
- Sanitize download filenames.
- Normalize successful local `yt-dlp` info.
- Handle local `yt-dlp` failures.
- Handle Edge/Playwright fallback ordering without launching a real browser in unit tests.
- Normalize browser fallback title and media response capture helpers.
- Normalize a successful fallback parser response.
- Handle fallback parser timeout/failure.
- Handle fallback parser response with missing video URL.
- Verify `/api/parse` returns expected JSON for mocked parser responses.
- Verify `/api/download` streams a mocked video response with attachment headers.

The provided Douyin share text can be used as sample input for URL extraction and manual end-to-end testing. Tests should not assert live parser output because Douyin content and third-party parser behavior can change.

## Local Run Target

Python 3.9+ is recommended. This machine has been verified with `python3.13`; Python 3.8 can only install older yt-dlp versions and is not suitable for the current Douyin parsing path.

Expected local workflow after implementation:

```bash
cd douyin_video_tool
python3.13 -m venv .venv-py313
source .venv-py313/bin/activate
pip install -r requirements.txt
python -m app.main
```

The app should print the local URL, for example `http://127.0.0.1:8000`.

Copying `config.example.json` is optional unless fallback parser settings are needed.

## Compliance And Safety Boundary

The tool is intended only for videos the user has the right to download. It must not implement login, CAPTCHA bypass, private-content scraping, payment bypass, DRM bypass, or other access-control circumvention.

## Parser Provider Strategy

Local `yt-dlp` is the default parser and downloader. The third-party parser provider remains configurable as a fallback and must not be hard-coded into route or frontend code.

Implementation should provide:

- A local `yt-dlp` adapter for parse and download.
- A generic fallback parser adapter that reads endpoint, token, and timeout from local config.
- One response-normalization function that maps provider output into `title`, `source_url`, `video_url`, `cover_url`, and `author`.
- Clear config and error messages when the parser endpoint is missing or returns an unsupported shape.

If a specific parser provider is selected later, only the adapter mapping should need adjustment.
