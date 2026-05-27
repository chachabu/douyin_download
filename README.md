# Douyin Video Tool

本机网页工具：粘贴抖音分享文本或链接，默认用本地 `yt-dlp` 解析和下载，复制视频标题并下载无水印视频。第三方解析接口只是可选 fallback。

## 功能

- 支持粘贴整段抖音分享文本。
- 自动提取第一个抖音链接。
- 默认通过本地 `yt-dlp` 解析和下载。
- 可选配置第三方解析接口作为 fallback。
- 前端显示标题、作者、封面、原始链接。
- 一键复制标题。
- 后端返回 `.mp4` 下载文件，避免浏览器跨域和文件名问题。

## 本地运行

建议使用 Python 3.9+。当前这台机器的 Python 3.8 仍可运行已安装的兼容版本，但 yt-dlp 已提示 Python 3.8 支持处于弃用状态。

```bash
cd douyin_video_tool
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.main
```

浏览器打开 `http://127.0.0.1:8000`。

## 可选配置

不配置 `config.json` 也可以先使用本地 `yt-dlp` 模式。

如果你想设置超时、关闭 yt-dlp 优先下载，或配置第三方 fallback，可以复制配置文件：

```bash
cp config.example.json config.json
```

示例：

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
  "prefer_ytdlp_download": true
}
```

真实 token 只放在本机 `config.json`，不要提交。

## 本地 yt-dlp 模式

默认流程：

1. 后端从分享文本提取抖音链接。
2. 本地 `yt-dlp` 读取视频标题、作者、封面和直链。
3. 下载时后端优先用 `yt-dlp` 下载到临时文件，再返回给浏览器。
4. 如果本地解析失败且配置了第三方解析接口，会尝试 fallback。

抖音页面和接口可能变化。如果某个链接突然失败，先升级依赖：

```bash
.venv/bin/pip install -U yt-dlp
```

如果解析时报 “Fresh cookies”，这是抖音要求新鲜浏览器 cookies。可以显式选择一个本机浏览器：

```json
{
  "ytdlp_cookies_from_browser": "safari"
}
```

可选值按 yt-dlp 支持范围填写，例如 `safari`、`chrome`、`edge`、`firefox`。也可以导出 Netscape cookies 文件后配置 `ytdlp_cookie_file`。这会读取本机浏览器 cookies，属于敏感本机状态，所以工具不会默认启用。

## 第三方 fallback 接口约定

配置了 `parser_api_url` 后，`generic` fallback 会把抖音链接发给第三方接口：

- `POST` 模式：JSON body 为 `{"url": "<douyin_url>"}`。
- `GET` 模式：query 参数为 `?url=<douyin_url>`。

字段名可通过 `parser_url_field` 修改。

返回 JSON 会被自动规范化。工具会递归查找常见字段：

- 标题：`title`、`desc`、`description`、`caption`、`text`
- 视频：`video_url`、`no_watermark_url`、`play_url`、`download_url`、`url_list` 等
- 封面：`cover_url`、`cover`、`origin_cover`、`thumbnail`
- 作者：`author`、`nickname`、`author_name`、`unique_id`

## 测试

```bash
pytest
```

## 边界

这个工具只用于你有权下载的公开视频。它不实现登录、验证码绕过、私密内容抓取、付费内容绕过、DRM 绕过或其他访问控制规避。
