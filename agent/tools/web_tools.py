"""
网络工具 — 搜索 / 抓取 / 维基百科
================================================
提供两组基础设施 + 三个通用工具：

1. 全局停止标志（run_pipeline.py 信号处理 / GUI「停止」按钮依赖）:
       request_stop() / reset_stop() / _check_stop()
2. 进度回调（GUI 实时进度条依赖）:
       set_progress_callback(cb) / clear_progress_callback()
       协议: cb(stage, detail)；保存成功发 ("save", "✅ ...")
3. 通用工具（agent.tools 包导出，ReAct/示例 Agent 共用）:
       web_search(query, max_results)   搜索引擎检索
       web_fetch(url)                   抓取网页并提取正文（不写库）
       wikipedia_search(query, ...)     维基百科摘要

采集入库工具 save_opinion / save_opinion_dry 位于 agent/collector.py
（与 _REALTIME_MODE 去重标志同模块）。
"""

from langchain_core.tools import tool

from utils.logger import get_logger

logger = get_logger("web_tools")

# ═══════════════════════ 1. 全局停止标志 ═══════════════════════

_stop_flag = False


def request_stop():
    """请求停止（GUI「停止」按钮 / run_pipeline 信号处理调用）"""
    global _stop_flag
    _stop_flag = True
    logger.info("收到停止请求，将在下一个检查点中断")


def reset_stop():
    """重置停止标志（每次启动采集前调用）"""
    global _stop_flag
    _stop_flag = False


def _check_stop():
    """检查停止标志，已置位则抛出 SystemExit 中断当前任务"""
    if _stop_flag:
        raise SystemExit("用户请求停止采集")


# ═══════════════════════ 2. 进度回调 ═══════════════════════

_progress_cb = None


def set_progress_callback(cb):
    """注册进度回调 cb(stage: str, detail: str)"""
    global _progress_cb
    _progress_cb = cb


def clear_progress_callback():
    """清除进度回调"""
    global _progress_cb
    _progress_cb = None


def _emit(stage: str, detail: str):
    """发送进度（回调异常不影响主流程）"""
    logger.info(f"[{stage}] {detail}")
    if _progress_cb is not None:
        try:
            _progress_cb(stage, detail)
        except Exception:
            pass


# ═══════════════════════ 内部：抓取引擎单例 ═══════════════════════

_engine = None


def _get_engine():
    global _engine
    if _engine is None:
        from spider.engines import FetchEngine
        _engine = FetchEngine()
    return _engine


def _fetch_and_parse_one(url: str) -> str:
    """抓取单个 URL 并返回格式化结果（线程安全，批量工具用）"""
    from spider.engines import FetchEngine
    from spider.parsers import parse_article
    # 快速引擎：极短延迟、1 次重试、8s 超时（批量模式下失败即放弃）
    engine = FetchEngine(min_delay=0.1, max_delay=0.3, timeout=8, max_retries=1)
    html, final_url = engine.get(url)
    article = parse_article(html, final_url)
    title = (article.get("title") or "").strip() or "（未提取到标题）"
    content = (article.get("content") or "").strip()
    published = article.get("published_at")
    pub_str = published.strftime("%Y-%m-%d %H:%M:%S") if published else "未知"
    if len(content) < 5:
        return f"URL: {final_url}\n标题: {title}\n⚠️ 正文过短（{len(content)} 字）"
    if len(content) > 2000:
        content = content[:2000] + f"\n...（截断，共 {len(content)} 字）"
    return (f"URL: {final_url}\n标题: {title}\n发布时间: {pub_str}\n正文: {content}")


# ═══════════════════════ 3. 通用工具 ═══════════════════════

@tool
def web_search(query: str, max_results: int = 5) -> str:
    """
    用搜索引擎检索网页，返回候选结果列表（标题 / URL / 摘要）。

    参数:
        query: 检索关键词，如 "比亚迪 海外 舆情"
        max_results: 返回条数，默认 5

    返回: 编号列表，供 web_fetch 进一步抓取
    """
    _check_stop()
    DDGS = None
    try:
        from ddgs import DDGS            # duckduckgo-search 的官方继任包
    except ImportError:
        try:
            from duckduckgo_search import DDGS
        except ImportError:
            return "❌ 未安装 ddgs / duckduckgo-search，无法使用搜索功能"

    try:
        _emit("search", f"检索「{query}」...")
        with DDGS() as ddgs:
            results = list(ddgs.text(query, region="wt-wt",
                                     safesearch="moderate",
                                     max_results=max_results))
    except Exception as e:
        _emit("search", f"❌ 检索失败: {e}")
        return f"❌ 搜索失败: {e}"

    if not results:
        return f"关键词「{query}」未检索到结果，请更换表述重试"

    _emit("search", f"「{query}」→ {len(results)} 条候选")
    lines = []
    for i, r in enumerate(results, 1):
        title = (r.get("title") or "").strip()
        href = (r.get("href") or "").strip()
        body = (r.get("body") or "").strip()[:120]
        lines.append(f"{i}. {title}\n   URL: {href}\n   摘要: {body}")
    return "\n".join(lines)


@tool
def web_fetch(url: str) -> str:
    """
    抓取指定 URL 的网页并提取结构化内容（标题 / 发布时间 / 正文）。
    只读取不写库；需要保存时请使用 save_opinion 工具。

    参数:
        url: 目标网页地址（http/https）

    返回: 提取出的标题、发布时间和正文（截断至 3000 字）
    """
    _check_stop()
    url = (url or "").strip()
    if not url.startswith(("http://", "https://")):
        return f"❌ 非法 URL: {url}"

    try:
        _emit("fetch", url[:100])
        html, final_url = _get_engine().get(url)
    except Exception as e:
        _emit("fetch", f"❌ 抓取失败: {url[:60]} {e}")
        return f"❌ 抓取失败: {e}"

    from spider.parsers import parse_article
    article = parse_article(html, final_url)
    title = (article.get("title") or "").strip() or "（未提取到标题）"
    content = (article.get("content") or "").strip()
    published = article.get("published_at")
    if published:
        pub_str = published.strftime("%Y-%m-%d %H:%M:%S")
    else:
        pub_str = "未知（保存时将被严格时间窗拦截，建议跳过或从页面中寻找确切日期）"

    if len(content) < 5:
        return f"URL: {final_url}\n标题: {title}\n⚠️ 正文提取失败或内容过短（{len(content)} 字），建议放弃该页面"

    if len(content) > 3000:
        content = content[:3000] + f"\n...（已截断，全文共 {len(content)} 字）"

    return (f"URL: {final_url}\n标题: {title}\n发布时间: {pub_str}\n"
            f"正文:\n{content}")


@tool
def web_fetch_batch(urls: str) -> str:
    """
    **批量抓取**多个 URL（并发，大幅加速）。从 web_search 拿到候选后，一次性传入所有想抓取的 URL。

    参数:
        urls: URL 列表，逗号或换行分隔，如 "https://a.com/1, https://b.com/2"
              上限 10 个，超出部分忽略

    返回: 每个 URL 的标题/发布时间/正文，用 "---" 分隔
    """
    _check_stop()
    import re as _re
    url_list = [u.strip() for u in _re.split(r'[\n,;]+', urls) if u.strip().startswith("http")]
    if not url_list:
        return "未提供有效 URL（均不以 http 开头）"
    url_list = url_list[:10]

    _emit("fetch", f"批量抓取 {len(url_list)} 个 URL（并发）")
    from concurrent.futures import ThreadPoolExecutor, as_completed

    results = {}
    with ThreadPoolExecutor(max_workers=min(5, len(url_list))) as pool:
        future_to_url = {pool.submit(_fetch_and_parse_one, u): u for u in url_list}
        for fut in as_completed(future_to_url):
            u = future_to_url[fut]
            try:
                results[u] = fut.result(timeout=15)
            except Exception as e:
                results[u] = f"❌ {u[:80]} 抓取失败: {e}"

    return "\n---\n".join(results[u] for u in url_list)


@tool
def wikipedia_search(query: str, lang: str = "zh", sentences: int = 3) -> str:
    """
    查询维基百科，返回词条摘要（背景知识补充用）。

    参数:
        query: 词条关键词
        lang: 语言版本，默认 zh（中文），可选 en
        sentences: 摘要句数，默认 3

    返回: 词条摘要文本
    """
    _check_stop()
    try:
        import wikipedia
    except ImportError:
        return "❌ 未安装 wikipedia 库"

    try:
        wikipedia.set_lang(lang)
        results = wikipedia.search(query)
        if not results:
            return f"维基百科未找到「{query}」相关词条"
        page = results[0]
        summary = wikipedia.summary(page, sentences=sentences)
        return f"【维基百科 · {page}】\n{summary}"
    except Exception as e:
        return f"❌ 维基百科查询失败: {e}"
