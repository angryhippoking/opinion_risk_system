"""
spider.core.base — BaseSpider / flatten_sources / 代理开关
================================================
- flatten_sources(): data/sources.json 扁平化（含 source_category / subgroup 键）
- BaseSpider: 通用站点爬虫，crawl() 抓取列表页 → 提取文章链接 → 逐篇解析
- start_proxy() / stop_proxy(): 通过环境变量开关 HTTP(S) 代理
"""

import os
import re
from urllib.parse import urljoin, urlparse

from lxml import html as lxml_html

from spider.engines import FetchEngine
from spider.parsers import parse_article, detect_lang
from spider.sources import load_sources
from utils.logger import get_logger

logger = get_logger("BaseSpider")

# 疑似文章页 URL 特征
_ARTICLE_HINT = re.compile(
    r"(/20\d{2}[/\-]|/article|/news|/content|/detail|/\d{4,}|\.s?html?$)",
    re.IGNORECASE,
)

_PROXY_KEYS = ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy")


def flatten_sources() -> list[dict]:
    """扁平化 sources.json，每项含 source_category / subgroup 兼容键"""
    flat = []
    for s in load_sources():
        item = dict(s)
        item["source_category"] = s.get("category", "")
        item["subgroup"] = s.get("subcategory", "")
        flat.append(item)
    return flat


def start_proxy(proxy: str | None = None) -> str | None:
    """开启代理（requests 会读取 HTTP(S)_PROXY 环境变量）。

    参数:
        proxy: 代理地址（如 http://127.0.0.1:7890），None 时读 SPIDER_PROXY 环境变量
    返回: 实际生效的代理地址（未设置返回 None）
    """
    proxy = proxy or os.getenv("SPIDER_PROXY")
    if proxy:
        for k in _PROXY_KEYS:
            os.environ[k] = proxy
        logger.info(f"代理已开启: {proxy}")
    return proxy


def stop_proxy():
    """关闭代理（清除代理环境变量）"""
    for k in _PROXY_KEYS:
        os.environ.pop(k, None)
    logger.info("代理已关闭")


class BaseSpider:
    """通用站点爬虫。

    使用方式:
        spider = BaseSpider(flatten_sources()[0])
        items = spider.crawl(max_items=5)   # [{source_name, url, title, content, lang, ...}]
    """

    def __init__(self, source: dict, engine: FetchEngine | None = None):
        self.source = source
        self.name = source.get("name", "unknown")
        self.category = source.get("source_category") or source.get("category", "")
        self.url = source.get("url", "")
        self.rss = source.get("rss")
        self.engine = engine or FetchEngine()

    # ── 条目构造 ──────────────────────────────────────────

    def _make_item(self, url: str, title: str = "", content: str = "",
                 lang: str | None = None, published_at=None) -> dict:
        """构造一条标准采集条目"""
        return {
            "source_name": self.name,
            "source_category": self.category,
            "url": url,
            "title": title,
            "content": content,
            "lang": lang or detect_lang(content),
            "published_at": published_at,
        }

    # ── 链接发现 ──────────────────────────────────────────

    def _links_from_rss(self, xml_text: str, limit: int) -> list[str]:
        try:
            doc = lxml_html.fromstring(xml_text.encode("utf-8", "ignore"))
        except Exception:
            return []
        links = []
        for el in doc.xpath("//item/link|//entry/link"):
            href = (el.text or el.get("href") or "").strip()
            if href.startswith("http"):
                links.append(href)
        return list(dict.fromkeys(links))[:limit]

    def _links_from_page(self, page_html: str, base_url: str, limit: int) -> list[str]:
        try:
            doc = lxml_html.fromstring(page_html)
            doc.make_links_absolute(base_url)
        except Exception:
            return []
        base_host = urlparse(base_url).netloc
        links = []
        for a in doc.xpath("//a[@href]"):
            href = a.get("href", "")
            if not href.startswith("http"):
                continue
            if urlparse(href).netloc != base_host:
                continue
            if _ARTICLE_HINT.search(urlparse(href).path):
                links.append(href.split("#")[0])
        return list(dict.fromkeys(links))[:limit]

    # ── 爬取 ──────────────────────────────────────────────

    def crawl(self, max_items: int = 5) -> list[dict]:
        """抓取源站点，返回解析后的文章条目列表（失败返回空列表）"""
        if not self.url:
            return []

        # 1) 发现候选文章链接
        index_url = self.rss or self.url
        try:
            index_html, final_index = self.engine.get(index_url)
        except Exception as e:
            logger.warning(f"[{self.name}] 列表页抓取失败: {e}")
            return []

        if self.rss:
            links = self._links_from_rss(index_html, max_items * 2)
        else:
            links = self._links_from_page(index_html, final_index, max_items * 2)

        if not links:
            logger.info(f"[{self.name}] 未发现文章链接")
            return []

        # 2) 逐篇抓取解析
        items: list[dict] = []
        for link in links:
            if len(items) >= max_items:
                break
            try:
                html, final_url = self.engine.get(link)
                article = parse_article(html, final_url)
                content = (article.get("content") or "").strip()
                if len(content) < 50:
                    continue
                items.append(self._make_item(
                    url=final_url,
                    title=article.get("title") or "",
                    content=content,
                    published_at=article.get("published_at"),
                ))
            except Exception as e:
                logger.debug(f"[{self.name}] 文章抓取失败 {link}: {e}")
                continue

        logger.info(f"[{self.name}] crawl 完成: {len(items)} 条")
        return items
