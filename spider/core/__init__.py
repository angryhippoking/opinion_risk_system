"""
spider.core — 兼容层：BaseSpider / DataCleaner / flatten_sources
供 agent/run_agent_gui.py 使用；底层复用 spider.engines / parsers / cleaner。
"""

from spider.core.base import BaseSpider, flatten_sources, start_proxy, stop_proxy
from spider.core.cleaner import DataCleaner

__all__ = [
    "BaseSpider", "flatten_sources", "start_proxy", "stop_proxy",
    "DataCleaner",
]
