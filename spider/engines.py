"""
网络抓取引擎 — requests 封装
================================
- fake-useragent 轮换 UA
- 每次请求前随机延迟（礼貌策略）
- 失败指数退避重试（2s / 4s / 8s）
- chardet 自动检测编码
"""

import random
import time

import requests

from utils.logger import get_logger

logger = get_logger("FetchEngine")

# 静态 UA 兜底（fake-useragent 初始化失败时使用）
_FALLBACK_UAS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:127.0) "
    "Gecko/20100101 Firefox/127.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.4 Safari/605.1.15",
]


def _build_ua():
    """构建 UA 生成器，失败则返回 None（走静态列表）"""
    try:
        from fake_useragent import UserAgent
        return UserAgent()
    except Exception as e:
        logger.warning(f"fake-useragent 初始化失败，使用静态 UA 列表: {e}")
        return None


class FetchEngine:
    """网页抓取引擎。

    使用方式:
        engine = FetchEngine()
        html, final_url = engine.get("https://example.com/news/1")
    """

    def __init__(self, min_delay: float = 0.3, max_delay: float = 1.0,
                 timeout: int = 10, max_retries: int = 2):
        self.min_delay = min_delay
        self.max_delay = max_delay
        self.timeout = timeout
        self.max_retries = max_retries
        self._ua = _build_ua()
        self._session = requests.Session()

    # ── 内部 ──────────────────────────────────────────────

    def _random_ua(self) -> str:
        if self._ua is not None:
            try:
                return self._ua.random
            except Exception:
                pass
        return random.choice(_FALLBACK_UAS)

    def _polite_delay(self):
        time.sleep(random.uniform(self.min_delay, self.max_delay))

    def _decode(self, resp: requests.Response) -> str:
        """正确解码响应文本（处理 GBK 等中文编码）"""
        if not resp.encoding or resp.encoding.lower() in ("iso-8859-1", "ascii"):
            resp.encoding = resp.apparent_encoding or "utf-8"
        return resp.text

    # ── 对外 ──────────────────────────────────────────────

    def get(self, url: str) -> tuple[str, str]:
        """抓取页面，返回 (html, final_url)。

        失败重试 max_retries 次后抛出最后一次异常。
        """
        last_err: Exception | None = None
        for attempt in range(self.max_retries):
            self._polite_delay()
            try:
                resp = self._session.get(
                    url,
                    headers={
                        "User-Agent": self._random_ua(),
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                    },
                    timeout=self.timeout,
                    allow_redirects=True,
                )
                resp.raise_for_status()
                ctype = resp.headers.get("Content-Type", "").lower()
                if "html" not in ctype and "xml" not in ctype and ctype:
                    raise ValueError(f"非 HTML 内容 (Content-Type: {ctype})")
                return self._decode(resp), resp.url
            except Exception as e:
                last_err = e
                wait = 1.5 * (attempt + 1)   # 1.5s / 3.0s
                logger.warning(f"抓取失败 [{attempt + 1}/{self.max_retries}] {url}: {e}，{wait}s 后重试")
                time.sleep(wait)
        raise RuntimeError(f"抓取失败（已重试 {self.max_retries} 次）: {url} -> {last_err}")
