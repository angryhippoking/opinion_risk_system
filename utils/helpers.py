"""
通用辅助函数
"""

import os
import json
import re
import time
from pathlib import Path
from typing import Optional, Any
from functools import wraps


# ═══════════════════════════════════════════════════════════
# 计时装饰器
# ═══════════════════════════════════════════════════════════

def timeit(func):
    """计时装饰器"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        result = func(*args, **kwargs)
        elapsed = time.perf_counter() - start
        print(f"[{func.__name__}] 耗时: {elapsed:.2f}s")
        return result
    return wrapper


# ═══════════════════════════════════════════════════════════
# JSON 处理
# ═══════════════════════════════════════════════════════════

def extract_json(text: str) -> Optional[dict]:
    """从文本中提取第一个 JSON 对象"""
    # 尝试直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 尝试提取 ```json ... ``` 块
    match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', text)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # 尝试匹配 { ... } 块
    stack = 0
    start = -1
    for i, ch in enumerate(text):
        if ch == '{':
            if stack == 0:
                start = i
            stack += 1
        elif ch == '}':
            stack -= 1
            if stack == 0 and start >= 0:
                try:
                    return json.loads(text[start:i + 1])
                except json.JSONDecodeError:
                    start = -1
                    continue

    return None


def safe_json_dumps(obj, **kwargs) -> str:
    """安全的 JSON 序列化（处理 datetime 等）"""
    def default(o):
        import datetime
        if isinstance(o, (datetime.datetime, datetime.date)):
            return o.isoformat()
        if hasattr(o, "__dict__"):
            return o.__dict__
        return str(o)

    return json.dumps(obj, ensure_ascii=False, default=default, **kwargs)


# ═══════════════════════════════════════════════════════════
# 文本处理
# ═══════════════════════════════════════════════════════════

def truncate(text: str, max_len: int = 200, suffix: str = "...") -> str:
    """截断文本"""
    if len(text) <= max_len:
        return text
    return text[:max_len - len(suffix)] + suffix


def clean_markdown(text: str) -> str:
    """清理 Markdown 格式标记"""
    # 移除代码块
    text = re.sub(r'```.*?```', '', text, flags=re.DOTALL)
    # 移除行内代码
    text = re.sub(r'`([^`]+)`', r'\1', text)
    # 移除加粗和斜体
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    # 移除链接 [text](url)
    text = re.sub(r'\[(.+?)\]\(.+?\)', r'\1', text)
    # 移除标题标记
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    return text.strip()


# ═══════════════════════════════════════════════════════════
# 环境检查
# ═══════════════════════════════════════════════════════════

def check_env() -> dict:
    """检查环境配置"""
    from utils.config import get_settings
    settings = get_settings()

    results = {}
    for provider in ["openai", "deepseek", "local"]:
        cfg = settings.get_provider_config(provider)
        results[provider] = {
            "configured": bool(cfg.api_key),
            "model": cfg.model,
            "base_url": cfg.base_url,
        }
    return results


def check_dependencies() -> dict:
    """检查关键依赖"""
    deps = {
        "langchain": "langchain",
        "langchain_openai": "langchain-openai",
        "chromadb": "chromadb",
        "python-dotenv": "dotenv",
        "jinja2": "jinja2",
        "pydantic": "pydantic",
    }

    results = {}
    for name, package in deps.items():
        try:
            __import__(package.replace("-", "_"))
            results[name] = "✅"
        except ImportError:
            results[name] = "❌ 未安装"
    return results


# ═══════════════════════════════════════════════════════════
# 重试机制
# ═══════════════════════════════════════════════════════════

def retry(max_retries: int = 3, delay: float = 1.0, backoff: float = 2.0):
    """重试装饰器"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            _delay = delay
            last_error = None
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_error = e
                    if attempt < max_retries:
                        print(f"[retry] {func.__name__} 失败 (attempt {attempt + 1}/{max_retries}): {e}")
                        time.sleep(_delay)
                        _delay *= backoff
            raise last_error
        return wrapper
    return decorator
