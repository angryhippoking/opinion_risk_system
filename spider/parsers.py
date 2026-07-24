"""
通用网页解析器 — 正文 / 标题 / 发布时间提取
================================================
不依赖站点定制规则，对任意新闻/资讯页可用：
- 正文：文本密度启发式（候选块内 <p> 总长度 - 链接文本惩罚）
- 标题：og:title → <title> → <h1>
- 发布时间：meta 标签 → <time datetime> → 正文头部日期正则
"""

import re
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Optional

from lxml import html as lxml_html

from utils.logger import get_logger

logger = get_logger("Parser")

# 需要剔除的非正文元素
_DROP_XPATH = "//script|//style|//noscript|//iframe|//form|//nav|//header|//footer|//aside"

# 候选正文容器
_BLOCK_XPATH = "//article|//main|//div|//section"

# 发布时间 meta 候选键
_DATE_META_KEYS = (
    "article:published_time", "og:published_time", "datepublished",
    "publishdate", "pubdate", "publish_date", "date", "_pubdate",
    "weibo: article:create_at", "createtime",
)

_DATE_RE = re.compile(
    r"(20\d{2})\s*[-/年.]\s*(\d{1,2})\s*[-/月.]\s*(\d{1,2})"
    r"(?:\s*日?\s*(\d{1,2})\s*[:时]\s*(\d{1,2}))?"
)

_CJK_RE = re.compile(r"[一-鿿]")


def detect_lang(text: str) -> str:
    """语种检测：优先 langdetect（支持全语种），失败回退 CJK 启发式。

    返回 ISO 639-1 代码（如 zh-cn / en / ja / fr / de / ar 等），
    不做白名单限制，任何语种都可入库。
    """
    if not text:
        return "unknown"
    try:
        from langdetect import detect as _ld
        from langdetect import DetectorFactory
        DetectorFactory.seed = 0           # 结果可复现
        return _ld(text[:2000])
    except Exception:
        pass
    sample = text[:2000]
    cjk = len(_CJK_RE.findall(sample))
    return "zh" if cjk / max(len(sample), 1) > 0.05 else "en"


def _parse_date_str(raw: str) -> Optional[datetime]:
    """尽力把字符串解析为 naive datetime，失败返回 None"""
    raw = (raw or "").strip()
    if not raw:
        return None
    # ISO 8601
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            dt = dt.astimezone().replace(tzinfo=None)
        return dt
    except ValueError:
        pass
    # RFC 2822
    try:
        dt = parsedate_to_datetime(raw)
        if dt is not None:
            return dt.astimezone().replace(tzinfo=None) if dt.tzinfo else dt
    except (TypeError, ValueError):
        pass
    # 常见格式
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
                "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M", "%Y/%m/%d"):
        try:
            return datetime.strptime(raw[:19], fmt)
        except ValueError:
            continue
    # 中文日期正则
    m = _DATE_RE.search(raw)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        h = int(m.group(4)) if m.group(4) else 0
        mi = int(m.group(5)) if m.group(5) else 0
        try:
            return datetime(y, mo, d, h, mi)
        except ValueError:
            return None
    return None


def _extract_title(doc) -> str:
    og = doc.xpath("//meta[@property='og:title']/@content")
    if og and og[0].strip():
        return og[0].strip()
    t = doc.xpath("//title/text()")
    if t and t[0].strip():
        # 去掉 "标题 - 网站名" 后缀
        return re.split(r"[-_|–—]", t[0].strip())[0].strip() or t[0].strip()
    h1 = doc.xpath("//h1//text()")
    if h1:
        return "".join(h1).strip()
    return ""


# 日期标签（用于头部文本兜底的邻近校验，避免误匹配导航/推荐区日期）
# 英文标签用词边界，防止 "update"/"candidate" 误命中 "date"
_DATE_LABEL_RE = re.compile(
    r"(发布时间|发布日期|出版日期|发表时间|时间|来源|日期|"
    r"\bpublished\b|\bpubdate\b|\bdate\b|\bposted\b)",
    re.IGNORECASE,
)


def _extract_published_at(doc) -> Optional[datetime]:
    # 1) meta 标签
    for key in _DATE_META_KEYS:
        vals = doc.xpath(
            f"//meta[translate(@property,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')='{key}']/@content"
            f" | //meta[translate(@name,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')='{key}']/@content"
            f" | //meta[translate(@itemprop,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')='{key}']/@content"
        )
        for v in vals:
            dt = _parse_date_str(v)
            if dt:
                return dt
    # 2) <time datetime="...">
    for v in doc.xpath("//time/@datetime"):
        dt = _parse_date_str(v)
        if dt:
            return dt
    # 3) 头部文本兜底：仅接受"日期标签"附近 30 字符内的日期，
    #    避免把导航栏/相关推荐里的日期误当作发布时间
    head_text = (doc.text_content() or "")[:800]
    for m in _DATE_RE.finditer(head_text):
        prefix = head_text[max(0, m.start() - 30):m.start()]
        if _DATE_LABEL_RE.search(prefix):
            dt = _parse_date_str(m.group(0))
            if dt:
                return dt
    return None


def _best_block(doc):
    """按文本密度选最优正文块"""
    best, best_score = None, 0.0
    for el in doc.xpath(_BLOCK_XPATH):
        ps = el.xpath(".//p")
        text_len = sum(len(p.text_content().strip()) for p in ps)
        if text_len < 60:
            continue
        link_len = sum(len(a.text_content()) for a in el.xpath(".//a"))
        score = text_len - 0.5 * link_len
        if score > best_score:
            best, best_score = el, score
    return best


def _extract_content(doc) -> str:
    block = _best_block(doc)
    if block is None:
        return ""
    ps = [p.text_content().strip() for p in block.xpath(".//p")]
    ps = [p for p in ps if len(p) > 10]
    if ps:
        return "\n".join(ps)
    return block.text_content().strip()


def parse_article(html: str, url: str = "") -> dict:
    """解析文章页，返回 {title, content, published_at, raw_html}。

    解析失败时返回 content 为空的 dict（由清洗层过滤）。
    """
    result = {"title": "", "content": "", "published_at": None, "raw_html": html}
    if not html:
        return result
    try:
        doc = lxml_html.fromstring(html)
    except Exception as e:
        logger.warning(f"HTML 解析失败 {url}: {e}")
        return result

    # 剔除非正文元素
    for bad in doc.xpath(_DROP_XPATH):
        try:
            bad.drop_tree()
        except Exception:
            pass

    result["title"] = _extract_title(doc)
    result["published_at"] = _extract_published_at(doc)
    result["content"] = _extract_content(doc)
    return result
