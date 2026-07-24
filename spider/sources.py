"""
数据源配置加载 — data/sources.json 扁平化
================================================
sources.json 为三级嵌套结构：
    {"sources": {大类: {子类: [ {name, url, ...}, ... ]}}}
扁平化为按 priority 降序的源列表，供调度选源使用。
"""

import json
from pathlib import Path

_DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "sources.json"


def load_sources(path: str | Path | None = None) -> list[dict]:
    """加载并扁平化数据源配置。

    返回: [{name, url, category, subcategory, priority, frequency, tags, rss}]
          按 priority 降序。文件缺失或损坏时返回空列表。
    """
    p = Path(path) if path else _DEFAULT_PATH
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return []

    flat: list[dict] = []
    for category, subcats in (data.get("sources") or {}).items():
        if not isinstance(subcats, dict):
            continue
        for subcategory, items in subcats.items():
            if not isinstance(items, list):
                continue
            for item in items:
                if not isinstance(item, dict) or not item.get("url"):
                    continue
                flat.append({
                    "name": item.get("name") or item["url"],
                    "url": item["url"],
                    "category": category,
                    "subcategory": subcategory,
                    "priority": int(item.get("priority") or 0),
                    "frequency": item.get("frequency", "daily"),
                    "tags": item.get("tags") or [],
                    "rss": item.get("rss"),
                })
    flat.sort(key=lambda s: s["priority"], reverse=True)
    return flat


def load_default_company(path: str | Path | None = None) -> str | None:
    """读取 spider/collector_config.json 中的默认公司名（companies[0].name）"""
    p = Path(path) if path else Path(__file__).resolve().parent / "collector_config.json"
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        companies = data.get("companies") or []
        if companies and isinstance(companies[0], dict):
            return companies[0].get("name")
    except Exception:
        pass
    return None
