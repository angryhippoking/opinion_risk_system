"""
采集 Agent — 关键词驱动的智能舆情采集
================================================
工具流：web_search 发现 URL → web_fetch 提取正文 → save_opinion 单条入库+清洗

对外入口（run_pipeline.py / run_pipeline_gui.py / run_agent_gui.py 均已按此调用）:

    CollectorAgent().realtime_collect(company_name="比亚迪")
        实时采集：时间窗 [今日 0:00, 当前]，当日 URL 去重

    CollectorAgent().historical_collect(company_name="比亚迪", days_back=7, max_items=20)
        历史采集：时间窗 [今日 0:00 往前 N 天, 今日 0:00]，不做当日去重

    CollectorAgent(dry_run=True)  # dry-run：save_opinion_dry 只预览不写库

模块级约定（agent/examples/test_collector_modes.py 验收契约）:
    _REALTIME_MODE      全局标志：realtime_collect 执行期间为 True（启用当日去重）
    _parse_published_at 发布时间解析，失败/为空回退当前时间
    save_opinion        入库工具：写 opinions_raw + 立即清洗写 opinions_cleaned
    save_opinion_dry    dry-run 工具：只返回预览 JSON，不写库
"""

import json
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Optional

from langchain_core.tools import tool

from agent.base import BaseAgent
from agent.prompts.collector_prompt import (
    COLLECTOR_SYSTEM_PROMPT,
    build_realtime_prompt,
    build_historical_prompt,
    build_generic_prompt,
)
from agent.tools.web_tools import (
    web_search, web_fetch, web_fetch_batch, _check_stop, _emit,
)
from db.crud import insert_raw, insert_cleaned, mark_cleaned, update_source_status
from db.database import SessionLocal
from db.models import OpinionRaw
from spider.parsers import detect_lang

# ═══════════════════════ 全局模式标志 ═══════════════════════

_REALTIME_MODE = False   # True = 实时采集（启用当日 URL 去重）

# 本轮采集成功保存计数（realtime/historical 开始时清零，save_opinion 成功时 +1）
# 历史采集循环据此判断是否到达 max_items 上限
_SESSION_SAVED = 0

# 单轮保存计数：每个 agent.run() 开始前清零，save_opinion 成功后 +1
# 超过上限时 save_opinion 返回强制停止信号，防止 LLM 不守提示词导致 recursion_limit 溢出
_ROUND_SAVES = 0
_ROUND_MAX = 8          # 每轮最多保存条数（多出来的由循环续采承担）


def _reset_saved_counter():
    global _SESSION_SAVED
    _SESSION_SAVED = 0


def _get_saved_count() -> int:
    return _SESSION_SAVED


def _inc_saved_count():
    global _SESSION_SAVED
    _SESSION_SAVED += 1


def _reset_round_counter():
    global _ROUND_SAVES
    _ROUND_SAVES = 0


def _inc_round_saves() -> int:
    """+1 并返回当前单轮保存数"""
    global _ROUND_SAVES
    _ROUND_SAVES += 1
    return _ROUND_SAVES


# 采集时间窗（realtime_collect / historical_collect 执行期间设置）
# 实时：[今日 0:00, 当前]；历史：[今日 0:00 往前 N 天, 今日 0:00]
_TIME_WINDOW: dict = {"start": None, "end": None}


def _set_time_window(start: Optional[datetime], end: Optional[datetime]):
    _TIME_WINDOW["start"] = start
    _TIME_WINDOW["end"] = end


def _clear_time_window():
    _TIME_WINDOW["start"] = None
    _TIME_WINDOW["end"] = None


def _check_time_window(published_dt: Optional[datetime]) -> Optional[str]:
    """严格时间窗校验：返回 None 表示通过，否则返回拒绝原因。

    规则（时间窗设置期间）：
    - 页面无明确发布时间 → 拒绝（无法确认在时间窗内）
    - 发布时间早于窗口起点或晚于窗口终点 → 拒绝
    未设置时间窗（通用采集/测试）→ 全部放行。
    """
    start, end = _TIME_WINDOW["start"], _TIME_WINDOW["end"]
    if start is None and end is None:
        return None
    if published_dt is None:
        return "页面无明确发布时间，无法确认在时间窗内，已拒绝"
    if start is not None and published_dt < start:
        return (f"发布时间 {published_dt:%Y-%m-%d %H:%M} 早于时间窗起点 "
                f"{start:%Y-%m-%d %H:%M}，已拒绝")
    if end is not None and published_dt > end:
        return (f"发布时间 {published_dt:%Y-%m-%d %H:%M} 晚于时间窗终点 "
                f"{end:%Y-%m-%d %H:%M}，已拒绝")
    return None


# ═══════════════════════ 发布时间解析 ═══════════════════════

_DATE_FORMATS = (
    "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
    "%Y-%m-%d", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M", "%Y/%m/%d",
    "%B %d, %Y", "%b %d, %Y",          # July 19, 2026 / Jul 19, 2026
    "%d %B %Y", "%d %b %Y",            # 19 July 2026
)


def _parse_published_at(value: str) -> datetime:
    """解析发布时间字符串，支持 ISO / 空格分隔 / 英文月份等格式。
    空串或解析失败时回退为当前时间。（测试契约要求的宽松版本）
    """
    s = (value or "").strip()
    if s:
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
            return dt.astimezone().replace(tzinfo=None) if dt.tzinfo else dt
        except ValueError:
            pass
        for fmt in _DATE_FORMATS:
            try:
                return datetime.strptime(s[:25], fmt)
            except ValueError:
                continue
    return datetime.now()


_RELATIVE_ZH = __import__("re").compile(
    r"(\d+)\s*(?:个)?(小时|分钟|天|周)前")
_RELATIVE_EN = __import__("re").compile(
    r"(\d+)\s+(hour|minute|day|week)s?\s+ago", __import__("re").IGNORECASE)


def _parse_relative(value: str) -> Optional[datetime]:
    """解析相对时间（"3小时前" / "2 days ago" / "刚刚" / "yesterday"），失败返回 None"""
    s = (value or "").strip()
    if not s:
        return None
    if s in ("刚刚", "刚才"):
        return datetime.now()
    if s.lower() == "yesterday":
        return datetime.now() - timedelta(days=1)
    now = datetime.now()
    m = _RELATIVE_ZH.search(s)
    if m:
        n, unit = int(m.group(1)), m.group(2)
        delta = {"分钟": timedelta(minutes=n), "小时": timedelta(hours=n),
                 "天": timedelta(days=n), "周": timedelta(weeks=n)}.get(unit)
        return now - delta if delta else None
    m = _RELATIVE_EN.search(s)
    if m:
        n, unit = int(m.group(1)), m.group(2).lower()
        delta = {"minute": timedelta(minutes=n), "hour": timedelta(hours=n),
                 "day": timedelta(days=n), "week": timedelta(weeks=n)}.get(unit)
        return now - delta if delta else None
    return None


def _parse_published_at_strict(value: str) -> Optional[datetime]:
    """严格版发布时间解析：解析失败/为空返回 None（用于时间窗校验）。

    与宽松版的区别：绝不回退为当前时间，确保"无法确认日期"的页面
    能被严格时间窗正确拒绝，而不是以"当前时间"蒙混过关。
    """
    s = (value or "").strip()
    if not s:
        return None
    # 先尝试相对时间（"3小时前"等），再尝试绝对时间
    dt = _parse_relative(s)
    if dt is not None:
        return dt
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt.astimezone().replace(tzinfo=None) if dt.tzinfo else dt
    except ValueError:
        pass
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(s[:25], fmt)
        except ValueError:
            continue
    return None


# ═══════════════════════ 入库工具 ═══════════════════════

def _today_zero() -> datetime:
    return datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)


def _is_duplicate_today(url: str) -> bool:
    """当日 URL 去重检查（仅 _REALTIME_MODE=True 时启用）"""
    db = SessionLocal()
    try:
        return db.query(
            db.query(OpinionRaw.id)
            .filter(OpinionRaw.url == url,
                    OpinionRaw.collected_at >= _today_zero())
            .exists()
        ).scalar()
    finally:
        db.close()


def _clean_immediately(raw_id: int, content: str) -> bool:
    """单条立即清洗：成功写 opinions_cleaned 并标记 raw.cleaned=True"""
    from spider.cleaner import clean_one, word_count_of
    ok, result = clean_one(SimpleNamespace(id=raw_id, content=content))
    if ok:
        lang = detect_lang(result)
        insert_cleaned(raw_id=raw_id, text=result, lang=lang,
                       word_count=word_count_of(result, lang))
    mark_cleaned(raw_id)
    return ok


@tool
def save_opinion(source_name: str, url: str, title: str, content: str,
                 source_category: str = "web_search",
                 published_at: str = "") -> str:
    """
    将一条舆情保存到数据库（写 opinions_raw 并立即清洗进 opinions_cleaned）。

    参数:
        source_name: 来源名称（站点名，如 "环球网"）
        url: 原文 URL
        title: 文章标题
        content: 正文纯文本（≥50 字，不含 HTML）
        source_category: 来源类别，默认 web_search
        published_at: 文章发布时间字符串（如 "2026-07-19" 或 "July 19, 2026"），
                      无法确定时传空串（回退为当前时间）

    返回: JSON 字符串 {"success": bool, "id"/"reason", "collected_at", "cleaned"}
    """
    _check_stop()
    url = (url or "").strip()
    if not url.startswith(("http://", "https://")):
        return json.dumps({"success": False, "reason": f"非法 URL: {url}"},
                          ensure_ascii=False)
    content = (content or "").strip()

    # 实时模式：当日 URL 去重（优先于内容校验，重复链接直接拦截）
    if _REALTIME_MODE and _is_duplicate_today(url):
        _emit("save", f"⏭ 当日去重拦截: {url[:80]}")
        return json.dumps({"success": False,
                           "reason": "当日 URL 去重：该链接今日已采集，跳过"},
                          ensure_ascii=False)

    if len(content) < 5:
        return json.dumps({"success": False, "reason": "正文过短（<5 字）"},
                          ensure_ascii=False)

    collected_dt = datetime.now()            # 系统采集时间
    published_dt = _parse_published_at_strict(published_at)   # 解析失败=None

    # 严格时间窗校验（realtime/historical 采集期间生效）
    reject = _check_time_window(published_dt)
    if reject:
        _emit("save", f"⏭ 时间窗拦截: {reject}")
        return json.dumps({"success": False, "reason": reject}, ensure_ascii=False)

    lang = detect_lang(content)
    category = source_category or "web_search"

    # 单轮保存硬上限：超 _ROUND_MAX+1 条后拒绝入库，迫使 LLM 结束本轮
    if _ROUND_SAVES > _ROUND_MAX + 1:
        _emit("save", f"⛔ 本轮已达硬上限，拒绝入库: {(title or url)[:60]}")
        return json.dumps({
            "success": False,
            "reason": f"本轮已达硬上限（{_ROUND_MAX} 条），此条未入库。请结束本轮采集！"
        }, ensure_ascii=False)

    try:
        record = insert_raw(
            source_name=source_name or "网络搜索",
            source_category=category,
            url=url, title=(title or "").strip() or url,
            content=content, lang=lang,
            collected_at=collected_dt, published_at=published_dt,
        )
        cleaned = _clean_immediately(record.id, content)
        update_source_status(source_name or "网络搜索", category, "success",
                             articles_collected=1, success=True)
    except Exception as e:
        _emit("save", f"❌ 入库失败: {e}")
        return json.dumps({"success": False, "reason": f"入库失败: {e}"},
                          ensure_ascii=False)

    _inc_saved_count()
    rnd = _inc_round_saves()
    _emit("save", f"✅ #{record.id} {(title or url)[:60]}")
    stop_hint = ""
    if rnd >= _ROUND_MAX:
        stop_hint = f" ⚠️ 本轮已存 {rnd}/{_ROUND_MAX} 条（上限即将触发硬拒绝），请停止本轮。"
    return json.dumps({
        "success": True, "id": record.id,
        "collected_at": collected_dt.isoformat(),
        "cleaned": cleaned,
        "round_saved": rnd,
        **({"message": stop_hint} if stop_hint else {}),
    }, ensure_ascii=False)


@tool
def save_opinion_dry(source_name: str, url: str, title: str, content: str,
                     source_category: str = "web_search",
                     published_at: str = "") -> str:
    """
    【dry-run】预览一条舆情的保存结果，不写入数据库。

    参数与 save_opinion 相同。返回: JSON {"success", "mode": "dry-run",
    "collected_at", "preview": {...}}
    """
    _check_stop()
    collected_dt = datetime.now()
    published_dt = _parse_published_at_strict(published_at)   # 解析失败=None

    # dry-run 同样执行严格时间窗校验，让预览结果与正式保存一致
    reject = _check_time_window(published_dt)
    if reject:
        _emit("save", f"⏭ [dry] 时间窗拦截: {reject}")
        return json.dumps({"success": False, "mode": "dry-run", "reason": reject},
                          ensure_ascii=False)

    content = (content or "").strip()
    _inc_saved_count()
    _emit("save", f"🧪 [dry] {(title or url)[:60]}")
    return json.dumps({
        "success": True,
        "mode": "dry-run",
        "collected_at": collected_dt.isoformat(),
        "preview": {
            "source_name": source_name, "url": url,
            "title": title, "content_len": len(content),
            "source_category": source_category or "web_search",
            "lang": detect_lang(content),
        },
    }, ensure_ascii=False)


# ═══════════════════════ 采集 Agent ═══════════════════════

class CollectorAgent(BaseAgent):
    """舆情采集 Agent：LLM 调度 web_search / web_fetch / save_opinion 完成采集"""

    def __init__(self, dry_run: bool = False, **kwargs):
        """
        参数:
            dry_run: True 时使用 save_opinion_dry（只预览不写库）
        """
        self.dry_run = dry_run
        kwargs.setdefault("recursion_limit", 200)
        super().__init__(**kwargs)

    @property
    def system_prompt(self) -> str:
        return COLLECTOR_SYSTEM_PROMPT

    @property
    def tools(self) -> list:
        save_tool = save_opinion_dry if self.dry_run else save_opinion
        return [web_search, web_fetch_batch, web_fetch, save_tool]

    # ── 内部 ──────────────────────────────────────────────

    @staticmethod
    def _resolve_company(company_name: Optional[str]) -> str:
        """未指定公司时，从 spider/collector_config.json 读默认公司"""
        if company_name:
            return company_name
        from spider.sources import load_default_company
        default = load_default_company()
        if not default:
            raise ValueError("未指定采集关键词，且 spider/collector_config.json 无默认公司")
        return default

    # ── 对外入口 ──────────────────────────────────────────

    def collect(self, company_name: str, max_items: int = 10) -> dict:
        """智能采集（通用模式）：围绕关键词搜索并保存最新相关信息，不限定时间窗。

        参数:
            company_name: 采集关键词（公司名）
            max_items: 目标条数

        返回: {"mode", "reply", "timestamp"} 或 {"error": str}
        """
        global _REALTIME_MODE
        if not company_name:
            return {"error": "company_name 不能为空"}
        try:
            _REALTIME_MODE = False
            _check_stop()
            _reset_round_counter()
            reply = self.run(build_generic_prompt(company_name, max_items))
            return {
                "mode": "dry-run" if self.dry_run else "live",
                "reply": reply,
                "timestamp": datetime.now().isoformat(),
            }
        except SystemExit:
            raise
        except Exception as e:
            self.logger.error(f"智能采集失败: {e}")
            return {"error": str(e)}

    def realtime_collect(self, company_name: Optional[str] = None) -> dict:
        """实时采集：时间范围 今日 0:00 → 当前，含当日 URL 去重。

        参数:
            company_name: 采集关键词（公司名），None 时读 collector_config.json 默认值

        返回: {"mode": "realtime", "time_range", "reply", "timestamp"} 或 {"error": str}
        """
        global _REALTIME_MODE
        try:
            company = self._resolve_company(company_name)
            start, end = _today_zero(), datetime.now()
            self.logger.info(f"实时采集 [{company}] {start:%Y-%m-%d %H:%M} ~ {end:%H:%M}")
            _check_stop()
            _REALTIME_MODE = True
            _set_time_window(start, end)
            _reset_saved_counter()
            _reset_round_counter()
            reply = self.run(build_realtime_prompt(company, start, end))
            return {
                "mode": "realtime",
                "time_range": f"{start:%Y-%m-%d %H:%M} ~ {end:%Y-%m-%d %H:%M}",
                "reply": reply,
                "timestamp": datetime.now().isoformat(),
            }
        except SystemExit:
            raise                        # 用户中断：按约定向上抛出
        except Exception as e:
            self.logger.error(f"实时采集失败: {e}")
            return {"error": str(e)}
        finally:
            _REALTIME_MODE = False
            _clear_time_window()

    def historical_collect(self, company_name: Optional[str] = None,
                           days_back: int = 7, max_items: int = 20) -> dict:
        """历史采集：时间范围 今日 0:00 往前 N 天 → 今日 0:00，不做当日去重。

        参数:
            company_name: 采集关键词（公司名），None 时读 collector_config.json 默认值
            days_back: 往前回溯天数
            max_items: 目标采集条数

        返回: {"mode": "historical", "time_range", "reply", "saved", "rounds",
               "timestamp"} 或 {"error": str}
        """
        global _REALTIME_MODE
        try:
            company = self._resolve_company(company_name)
            end = _today_zero()
            start = end - timedelta(days=days_back)
            self.logger.info(f"历史采集 [{company}] {start:%Y-%m-%d} ~ {end:%Y-%m-%d}（上限 {max_items} 条，未达标将持续采集）")
            _REALTIME_MODE = False
            _set_time_window(start, end)
            _reset_saved_counter()

            rounds_log: list[str] = []
            round_no = 0
            # 循环续采：未达上限且用户未停止就一直采集
            while _get_saved_count() < max_items:
                _check_stop()                    # 用户点击停止 → SystemExit
                round_no += 1
                before = _get_saved_count()
                _emit("collect", f"🔄 第 {round_no} 轮续采（已存 {before}/{max_items} 条）")
                self.logger.info(f"第 {round_no} 轮续采（已存 {before}/{max_items}）")

                _reset_round_counter()
                reply = self.run(build_historical_prompt(
                    company, start, end, max_items,
                    round_no=round_no, already_saved=before))
                # 只截取 LLM 回复的前 100 字做简短摘要
                rounds_log.append(f"第{round_no}轮: {(reply or '').strip()[:100]}")

                gained = _get_saved_count() - before
                self.logger.info(f"第 {round_no} 轮新增 {gained} 条（累计 {_get_saved_count()}/{max_items}）")
                _emit("collect", f"第 {round_no} 轮新增 {gained} 条（累计 {_get_saved_count()}/{max_items}）")

                if _get_saved_count() >= max_items:
                    break
                if gained == 0:
                    import time as _time
                    _time.sleep(5)

            saved = _get_saved_count()
            summary = f"历史采集完成：共 {round_no} 轮，成功保存 {saved}/{max_items} 条（{start:%Y-%m-%d} ~ {end:%Y-%m-%d}）"
            return {
                "mode": "historical",
                "time_range": f"{start:%Y-%m-%d %H:%M} ~ {end:%Y-%m-%d %H:%M}",
                "reply": summary,
                "saved": saved,
                "rounds": round_no,
                "timestamp": datetime.now().isoformat(),
            }
        except SystemExit:
            raise
        except Exception as e:
            self.logger.error(f"历史采集失败: {e}")
            return {"error": str(e)}
        finally:
            _REALTIME_MODE = False
            _clear_time_window()