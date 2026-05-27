import re
from urllib.parse import urlparse


DOUYIN_URL_RE = re.compile(
    r"https?://(?:[A-Za-z0-9.-]+\.)?(?:douyin\.com|iesdouyin\.com)/(?:[^\s，。！？；、<>\"']+)",
    re.IGNORECASE,
)

INVALID_FILENAME_CHARS_RE = re.compile(r'[\\/:*?"<>|\r\n\t]+')
WHITESPACE_RE = re.compile(r"\s+")
HASHTAG_RE = re.compile(r"#\s*([^#\r\n]+?)\s*(?=#|https?://|$)")
BRACKET_TITLE_RE = re.compile(r"【([^】]+)】")


def extract_douyin_url(text):
    if not text:
        return None
    match = DOUYIN_URL_RE.search(text)
    if not match:
        return None
    return match.group(0).rstrip(".,;:，。；：!！?？)")


def extract_title_hint(text):
    if not text:
        return None

    hashtag_match = HASHTAG_RE.search(text)
    if hashtag_match:
        title = hashtag_match.group(1).strip()
        if title:
            return title

    bracket_match = BRACKET_TITLE_RE.search(text)
    if bracket_match:
        title = bracket_match.group(1).strip()
        if title:
            return title

    return None


def sanitize_filename(title, fallback="douyin-video", max_length=120):
    value = (title or "").strip() or fallback
    value = INVALID_FILENAME_CHARS_RE.sub(" ", value)
    value = WHITESPACE_RE.sub(" ", value).strip(" .")
    if not value:
        value = fallback
    return value[:max_length].strip(" .") or fallback


def is_http_url(url):
    if not isinstance(url, str):
        return False
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
