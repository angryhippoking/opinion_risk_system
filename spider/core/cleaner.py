"""
spider.core.cleaner — DataCleaner（dict 条目级清洗，供 run_agent_gui 使用）
底层规则复用 spider.cleaner（与入库清洗管线一致）。
"""

from spider.cleaner import (
    MIN_TEXT_LEN,
    normalize_text, count_junk_hits, word_count_of, _JUNK_THRESHOLD,
)
from spider.parsers import detect_lang


class DataCleaner:
    """条目清洗器。

    使用方式:
        cleaner = DataCleaner()
        result = cleaner.clean(item)   # item: dict(url/title/content/lang...)
        # 通过 → {"text", "lang", "word_count"}；拒绝 → None
    """

    def clean(self, item: dict) -> dict | None:
        content = (item or {}).get("content", "") or ""
        text = normalize_text(content)
        if len(text) < MIN_TEXT_LEN:
            return None

        lang = item.get("lang") or detect_lang(text)

        if count_junk_hits(text) >= _JUNK_THRESHOLD:
            return None

        return {
            "text": text,
            "lang": lang,
            "word_count": word_count_of(text, lang),
        }

    # 兼容别名
    def clean_item(self, item: dict) -> dict | None:
        return self.clean(item)
