# Douyin Video Tool

本机网页工具：粘贴抖音分享文本或链接，调用你配置的第三方解析接口，复制视频标题并下载无水印视频。

## 功能

- 支持粘贴整段抖音分享文本。
- 自动提取第一个抖音链接。
- 通过后端调用第三方解析接口。
- 前端显示标题、作者、封面、原始链接。
- 一键复制标题。
- 后端代理下载 `.mp4`，避免浏览器跨域和文件名问题。

## 本地运行

```bash
cd douyin_video_tool
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp config.example.json config.json
```

编辑 `config.json`，填入你的解析接口：

```json
{
  "parser_api_url": "https://parser.example.invalid/parse",
  "parser_api_token": "",
  "parser_auth_header": "Authorization",
  "parser_auth_scheme": "Bearer",
  "parser_provider": "generic",
  "parser_request_method": "POST",
  "parser_url_field": "url",
  "request_timeout_seconds": 20
}
```

启动：

```bash
python -m app.main
```

浏览器打开 `http://127.0.0.1:8000`。

## 解析接口约定

默认 `generic` 模式会把抖音链接发给配置的第三方接口：

- `POST` 模式：JSON body 为 `{"url": "<douyin_url>"}`。
- `GET` 模式：query 参数为 `?url=<douyin_url>`。

字段名可通过 `parser_url_field` 修改。

返回 JSON 会被自动规范化。工具会递归查找常见字段：

- 标题：`title`、`desc`、`description`、`caption`、`text`
- 视频：`video_url`、`no_watermark_url`、`play_url`、`download_url`、`url_list` 等
- 封面：`cover_url`、`cover`、`origin_cover`、`thumbnail`
- 作者：`author`、`nickname`、`author_name`、`unique_id`

真实 token 只放在本机 `config.json`，不要提交。

## 测试

```bash
pytest
```

## 边界

这个工具只用于你有权下载的公开视频。它不实现登录、验证码绕过、私密内容抓取、付费内容绕过、DRM 绕过或其他访问控制规避。
