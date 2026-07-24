"""
spider 包 — 网络抓取 / 解析 / 清洗
"""

from spider.engines import FetchEngine
from spider.parsers import parse_article, detect_lang
from spider.sources import load_sources, load_default_company

__all__ = [
    "FetchEngine",
    "parse_article",
    "detect_lang",
    "load_sources",
    "load_default_company",
]
