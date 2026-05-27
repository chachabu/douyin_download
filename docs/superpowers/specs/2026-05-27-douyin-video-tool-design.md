# Douyin Video Tool Design

Date: 2026-05-27

## Goal

Build a local browser-based tool for downloading no-watermark Douyin videos and copying video titles from Douyin share text or links.

The first version focuses on one video at a time:

1. Paste a Douyin share text or URL.
2. Parse the video title and no-watermark video URL through a configured third-party parser.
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
- Call a configured third-party parser API.
- Return normalized metadata to the frontend.
- Proxy video downloads through the backend so the browser receives a usable attachment.
- Keep private parser tokens in local config, not in source code or docs.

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
  - Calls the configured third-party parser.
  - Normalizes parser responses.
  - Proxies video downloads.
- Configuration:
  - `config.example.json` documents required fields with placeholder values.
  - Local `config.json` stores real parser endpoint and optional token.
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
3. Call the configured third-party parser.
4. Normalize the parser response.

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

The exact title, author, cover URL, and video URL depend on the third-party parser response.

### `GET /api/download`

Query parameters:

- `url`: no-watermark video URL returned by `/api/parse`.
- `title`: optional title used for the download filename.

Backend behavior:

1. Fetch the video URL with a timeout.
2. Stream the response to the browser.
3. Set `Content-Disposition` so the browser downloads an `.mp4` file.
4. Sanitize the filename to avoid illegal path characters.

## Error Handling

Expected user-facing errors:

- No Douyin URL found in the pasted text.
- Parser endpoint is not configured.
- Parser request timed out.
- Parser returned an unsupported response.
- Parser returned no no-watermark video URL.
- Video download request failed.
- Video download response is empty or not reachable.
- Clipboard copy failed.

Backend errors should use stable error codes and concise messages. The frontend should show friendly text and keep the original input intact so the user can retry.

## Configuration

`config.example.json` will include placeholders:

```json
{
  "parser_api_url": "https://parser.example.invalid/parse",
  "parser_api_token": "",
  "request_timeout_seconds": 20
}
```

`config.json` is local-only and must not be committed.

The parser adapter should be isolated behind a small function or class so a future parser API change does not affect frontend or route code.

## Testing

Focused tests for the first version:

- Extract Douyin URL from full share text.
- Reject text with no Douyin URL.
- Sanitize download filenames.
- Normalize a successful parser response.
- Handle parser timeout/failure.
- Handle parser response with missing video URL.
- Verify `/api/parse` returns expected JSON for mocked parser responses.
- Verify `/api/download` streams a mocked video response with attachment headers.

The provided Douyin share text can be used as sample input for URL extraction and manual end-to-end testing. Tests should not assert live parser output because Douyin content and third-party parser behavior can change.

## Local Run Target

Expected local workflow after implementation:

```bash
cd douyin_video_tool
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp config.example.json config.json
python -m app.main
```

The app should print the local URL, for example `http://127.0.0.1:8000`.

## Compliance And Safety Boundary

The tool is intended only for videos the user has the right to download. It must not implement login, CAPTCHA bypass, private-content scraping, payment bypass, DRM bypass, or other access-control circumvention.

## Parser Provider Strategy

The third-party parser provider must remain configurable. The first implementation should not hard-code a single provider into route or frontend code.

Implementation should provide:

- A generic parser adapter that reads endpoint, token, and timeout from local config.
- One response-normalization function that maps provider output into `title`, `source_url`, `video_url`, `cover_url`, and `author`.
- Clear config and error messages when the parser endpoint is missing or returns an unsupported shape.

If a specific parser provider is selected later, only the adapter mapping should need adjustment.
