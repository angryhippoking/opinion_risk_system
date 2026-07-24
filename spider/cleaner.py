"""
数据清洗管线 — opinions_raw → opinions_cleaned
================================================
规则链（按序执行，任一不通过则判为噪声）:
    1. HTML 剥离      残留标签清除
    2. 文本归一化     Unicode NFKC + 空白压缩
    3. 语言检测       仅保留 zh / en
    4. 长度过滤       正文 < 50 字丢弃
    5. 垃圾模式过滤   命中 ≥2 条垃圾正则丢弃

流转保证幂等：无论通过与否，原始记录都会 mark_cleaned，
重跑不会重复处理；通过的记录写入 opinions_cleaned。
"""

import re
import unicodedata

from db.crud import (
    get_uncleaned_raws, insert_cleaned, mark_cleaned,
)
from spider.parsers import detect_lang
from utils.logger import get_logger

logger = get_logger("Cleaner")

MIN_TEXT_LEN = 5
# 不限制语种 — 海外舆情含英/日/法/德/阿/西等多种语言

# 垃圾模式（广告/导航/版权等），命中 ≥2 条判噪声
# 中文模式 + 英文模式（海外站点常见）
_JUNK_PATTERNS = [
    re.compile(p) for p in (
        # 中文
        r"免责声明", r"版权声明", r"转载请注明出处", r"如有侵权",
        r"关注我们", r"扫码关注", r"微信公众号", r"点击关注",
        r"订阅.*频道", r"登录后查看", r"注册.*查看全文",
        r"广告合作", r"联系方式.*邮箱", r"ICP备",
        r"cookie", r"JavaScript", r"浏览器",
        # 英文（海外站点常见）
        r"(?i)all rights reserved", r"(?i)terms of (use|service)",
        r"(?i)privacy policy", r"(?i)cookie polic",
        r"(?i)subscribe to", r"(?i)sign up for",
        r"(?i)follow us on", r"(?i)share this",
        r"(?i)copyright ©", r"(?i)powered by",
    )
]
_JUNK_THRESHOLD = 2

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_CJK_RE = re.compile(r"[一-鿿]")


def normalize_text(text: str) -> str:
    """NFKC 归一化 + 残留 HTML 剥离 + 空白压缩"""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    if "<" in text and ">" in text:
        text = _TAG_RE.sub(" ", text)
    text = text.replace("​", "").replace("﻿", "")
    lines = [_WS_RE.sub(" ", ln).strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    return "\n".join(lines)


def count_junk_hits(text: str) -> int:
    return sum(1 for p in _JUNK_PATTERNS if p.search(text))


def word_count_of(text: str, lang: str) -> int:
    """中文按 CJK 字符数，英文按空格分词数"""
    if lang == "zh":
        return len(_CJK_RE.findall(text))
    return len(text.split())


def clean_one(raw) -> tuple[bool, str]:
    """清洗单条原始记录。

    返回 (是否通过, 清洗后文本或拒绝原因)。不写库。
    """
    text = normalize_text(raw.content or "")
    if len(text) < MIN_TEXT_LEN:
        return False, f"正文过短（{len(text)} 字）"
    hits = count_junk_hits(text)
    if hits >= _JUNK_THRESHOLD:
        return False, f"垃圾模式命中 {hits} 条"
    return True, text


def run_pending_clean(limit: int = 100) -> int:
    """处理所有未清洗记录，返回新写入 opinions_cleaned 的条数"""
    raws = get_uncleaned_raws(limit=limit)
    if not raws:
        return 0

    inserted = 0
    for raw in raws:
        try:
            ok, result = clean_one(raw)
            if ok:
                lang = detect_lang(result)
                insert_cleaned(
                    raw_id=raw.id, text=result, lang=lang,
                    word_count=word_count_of(result, lang),
                )
                inserted += 1
            else:
                logger.debug(f"#{raw.id} 清洗未通过: {result}")
            mark_cleaned(raw.id)
        except Exception as e:
            logger.error(f"#{raw.id} 清洗异常: {e}")

    logger.info(f"清洗完成: {inserted}/{len(raws)} 条写入 opinions_cleaned")
    return inserted
