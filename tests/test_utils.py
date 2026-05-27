from app.utils import extract_douyin_url, extract_title_hint, sanitize_filename


SAMPLE_SHARE_TEXT = (
    "3.35 复制打开抖音，看看【zhenzhen的作品】# AI睡前宵夜撒娇记 # 随变app # 萌萌可... "
    "https://v.douyin.com/3Yik2RZIU8g/ :1pm 11/30 X@Z.MJ Qkc:/"
)


def test_extract_douyin_url_from_full_share_text():
    assert extract_douyin_url(SAMPLE_SHARE_TEXT) == "https://v.douyin.com/3Yik2RZIU8g/"


def test_extract_douyin_url_returns_none_when_missing():
    assert extract_douyin_url("no douyin link here") is None


def test_extract_title_hint_prefers_first_hashtag():
    assert extract_title_hint(SAMPLE_SHARE_TEXT) == "AI睡前宵夜撒娇记"


def test_sanitize_filename_removes_illegal_characters():
    assert sanitize_filename('a/b:c*?"<>| title') == "a b c title"


def test_sanitize_filename_uses_fallback_for_empty_titles():
    assert sanitize_filename("   ") == "douyin-video"
