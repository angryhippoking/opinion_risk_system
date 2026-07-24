"""
舆情风险监测平台 — 全自动流水线（4 线程并行版）
================================================

采集 → 分析 → 预警 → 报告，四个 Agent 各自独立线程运行，通过数据库解耦。

架构:
    ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐
    │ Collector   │  │ Analyzer    │  │ Alerter     │  │ Reporter    │
    │ 实时采集     │  │ 轮询未分析   │  │ 轮询未预警   │  │ 时间窗+补报  │
    │ 定时循环     │  │ 无数据等待   │  │ 无数据等待   │  │ 无数据等待   │
    └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘
          ↑                ↑                ↑                ↑
          └────────────────┴────────────────┴────────────────┘
                           共享数据库 (SQLite)

使用方式:
    python run_pipeline.py                      # 启动全流程
    python run_pipeline.py --no-collect         # 跳过采集
    python run_pipeline.py --no-report          # 跳过报告
    python run_pipeline.py --once               # 单次测试（强制报告+各阶段跑一轮）
    python run_pipeline.py --history            # 执行一次历史采集（往前 N 天）
    python run_pipeline.py --history-days 14    # 历史采集天数
    python run_pipeline.py --interval 30        # 轮询间隔 30 秒（默认 60）
    python run_pipeline.py --company 比亚迪      # 指定目标公司
"""

import sys
import os
import time
import signal
import traceback
import argparse
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

# 确保项目根目录在 sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()

from utils.logger import get_logger

logger = get_logger("Pipeline")

# ── 运行状态 ──────────────────────────────────────────────────
_stop_event = threading.Event()        # 通知所有线程退出
_stats_lock = threading.Lock()         # 保护统计计数器
_stats = {
    "collect": 0, "analyze": 0, "alert": 0, "report": 0,
    "errors": 0, "iteration": 0,
}


def _signal_handler(sig, frame):
    logger.info(f"收到信号 {sig}，正在优雅退出...")
    _stop_event.set()
    # 同时通知 web_tools 的全局停止标志，中断正在执行的 Agent
    try:
        from agent.tools.web_tools import request_stop
        request_stop()
    except Exception:
        pass


signal.signal(signal.SIGINT, _signal_handler)
try:
    signal.signal(signal.SIGTERM, _signal_handler)
except AttributeError:
    pass  # Windows 无 SIGTERM


# ═══════════════════════════════════════════════════════════════
# 阶段 1：采集 — 实时模式
# ═══════════════════════════════════════════════════════════════

def run_collect_realtime(config: dict) -> dict:
    """
    实时采集：采集今天 0:00 到当前时间的信息，含当日 URL 去重。

    返回: {"collected": int, "error": str|None}
    """
    stage_name = "采集"
    logger.info(f"[{stage_name}] 实时采集开始...")

    try:
        from agent.collector import CollectorAgent

        company = config.get("company")
        agent = CollectorAgent()
        result = agent.realtime_collect(company_name=company)

        if "error" in result:
            raise RuntimeError(result["error"])

        reply_preview = result.get("reply", "")[:300]
        logger.info(f"[{stage_name}] 完成: {reply_preview}")
        return {"collected": 1, "error": None, "reply": reply_preview}

    except Exception as e:
        logger.error(f"[{stage_name}] 失败:\n{traceback.format_exc()}")
        return {"collected": 0, "error": str(e)}


def run_collect_historical(config: dict) -> dict:
    """
    历史采集：采集今天 0:00 往前 N 天的信息，不做当日去重。
    用于首次初始化或补采历史数据。

    返回: {"collected": int, "error": str|None}
    """
    stage_name = "历史采集"
    days = config.get("history_days", 7)
    max_items = config.get("history_max_items", 20)
    logger.info(f"[{stage_name}] 往前 {days} 天, 上限 {max_items} 篇...")

    try:
        from agent.collector import CollectorAgent

        company = config.get("company")
        agent = CollectorAgent()
        result = agent.historical_collect(company_name=company, days_back=days, max_items=max_items)

        if "error" in result:
            raise RuntimeError(result["error"])

        reply_preview = result.get("reply", "")[:300]
        logger.info(f"[{stage_name}] 完成: {reply_preview}")
        return {"collected": 1, "error": None, "reply": reply_preview}

    except Exception as e:
        logger.error(f"[{stage_name}] 失败:\n{traceback.format_exc()}")
        return {"collected": 0, "error": str(e)}


# ═══════════════════════════════════════════════════════════════
# 阶段 2：分析
# ═══════════════════════════════════════════════════════════════

def run_analyze_stage(config: dict) -> dict:
    """
    从数据库取 sentiment_label IS NULL 的记录，逐条调用 AnalyzerAgent 分析并回填。

    返回: {"analyzed": int, "errors": int, "error": str|None}
    """
    stage_name = "分析"
    logger.info(f"[{stage_name}] 检查待分析数据...")

    try:
        from db.crud import get_unanalyzed
        from agent.analyzer import AnalyzerAgent

        limit = config.get("analyze_batch_size", 20)
        opinions = get_unanalyzed(limit=limit)

        if not opinions:
            logger.debug(f"[{stage_name}] 无待分析数据")
            return {"analyzed": 0, "errors": 0, "error": None}

        logger.info(f"[{stage_name}] 发现 {len(opinions)} 条待分析")
        agent = AnalyzerAgent(use_knowledge_base=True, temperature=0.1)

        analyzed = 0
        errors = 0
        for i, opinion in enumerate(opinions):
            if _stop_event.is_set():
                break
            try:
                logger.debug(f"[{stage_name}] #{opinion.id} [{i+1}/{len(opinions)}] 分析中... {(opinion.text or '')[:50]}")
                agent.analyze_and_save(opinion.text, db_opinion=opinion)
                analyzed += 1
            except Exception as e:
                errors += 1
                logger.error(
                    f"[{stage_name}] opinion_id={opinion.id} 分析失败: {e}"
                )

        logger.info(f"[{stage_name}] 完成: 分析 {analyzed} 条, 失败 {errors} 条")
        return {"analyzed": analyzed, "errors": errors, "error": None}

    except Exception as e:
        logger.error(f"[{stage_name}] 异常:\n{traceback.format_exc()}")
        return {"analyzed": 0, "errors": 0, "error": str(e)}


# ═══════════════════════════════════════════════════════════════
# 阶段 3：预警
# ═══════════════════════════════════════════════════════════════

def _get_analyzed_without_alerts(limit: int = 50) -> list:
    """
    查询已分析但未生成预警的记录。
    条件: sentiment_label IS NOT NULL 且 alerts 表中无对应 opinion_id。
    """
    from db.database import SessionLocal
    from db.models import OpinionCleaned, Alert

    db = SessionLocal()
    try:
        alerted_sub = db.query(Alert.opinion_id).distinct().subquery()
        q = (
            db.query(OpinionCleaned)
            .filter(
                OpinionCleaned.sentiment_label.isnot(None),
                ~OpinionCleaned.id.in_(alerted_sub),
            )
            .order_by(OpinionCleaned.analyzed_at.desc())
            .limit(limit)
        )
        return q.all()
    finally:
        db.close()


def run_alert_stage(config: dict) -> dict:
    """
    查询已分析但未生成预警的记录，逐条调用 AlertAgent.evaluate 并写入 alerts。

    返回: {"alerted": int, "skipped": int, "errors": int, "error": str|None}
    """
    stage_name = "预警"
    logger.info(f"[{stage_name}] 检查待评估数据...")

    try:
        from agent.alerter import AlertAgent

        limit = config.get("alert_batch_size", 50)
        opinions = _get_analyzed_without_alerts(limit=limit)

        if not opinions:
            logger.debug(f"[{stage_name}] 无待评估数据")
            return {"alerted": 0, "skipped": 0, "errors": 0, "error": None}

        logger.info(f"[{stage_name}] 发现 {len(opinions)} 条待评估")
        alerter = AlertAgent(use_llm_enhance=False, auto_save=True)

        alerted = 0
        skipped = 0
        errors = 0

        for i, op in enumerate(opinions):
            if _stop_event.is_set():
                break
            try:
                entities = None
                if op.entities:
                    import json
                    try:
                        entities = json.loads(op.entities) if isinstance(op.entities, str) else op.entities
                    except json.JSONDecodeError:
                        entities = []

                analysis = {
                    "sentiment_label": op.sentiment_label,
                    "sentiment_score": op.sentiment_score or 0.0,
                    "risk_level": op.risk_level,
                    "risk_type": op.risk_type,
                    "entities": entities or [],
                    "summary": op.summary or "",
                }

                alert = alerter.evaluate(analysis, opinion_id=op.id)
                if alert:
                    alerted += 1
                    logger.info(
                        f"[{stage_name}] 🔴{alert['level']} [{i+1}/{len(opinions)}] opinion_id={op.id} → "
                        f"alert_id={alert.get('alert_id', '?')} | {alert['title'][:50]}"
                    )
                else:
                    skipped += 1
                    logger.debug(f"[{stage_name}] ⏭ [{i+1}/{len(opinions)}] opinion_id={op.id} 低风险，跳过")
                    # 标记已评估，避免下一轮重复查询
                    try:
                        from db.crud import mark_alert_skipped
                        mark_alert_skipped(op.id)
                    except Exception:
                        pass

            except Exception as e:
                errors += 1
                logger.error(
                    f"[{stage_name}] opinion_id={op.id} 预警失败: {e}"
                )

        logger.info(
            f"[{stage_name}] 完成: 触发 {alerted} 条预警, "
            f"跳过 {skipped} 条（低风险）, 失败 {errors} 条"
        )
        return {"alerted": alerted, "skipped": skipped, "errors": errors, "error": None}

    except Exception as e:
        logger.error(f"[{stage_name}] 异常:\n{traceback.format_exc()}")
        return {"alerted": 0, "skipped": 0, "errors": 0, "error": str(e)}


# ═══════════════════════════════════════════════════════════════
# 阶段 4：报告
# ═══════════════════════════════════════════════════════════════

def _report_exists(report_type: str, label: str) -> bool:
    """检查是否已存在同名报告（防止重复生成）"""
    try:
        from db.database import SessionLocal
        from db.models import Report
        db = SessionLocal()
        try:
            q = db.query(Report).filter(
                Report.type == report_type,
                Report.title.contains(label),
            )
            return q.count() > 0
        finally:
            db.close()
    except Exception:
        return False


def _get_unreported_days() -> list[str]:
    """
    查询数据库中有已分析数据但没有日报覆盖的日期列表（基于文章发布时间）。
    用于补报：以往已有数据没有报告也会自动生成。
    """
    try:
        from db.database import SessionLocal
        from db.models import OpinionCleaned, OpinionRaw, Report
        from sqlalchemy import func

        db = SessionLocal()
        try:
            # 用文章发布时间而非分析时间，join opinions_raw
            dates = (
                db.query(func.date(func.coalesce(OpinionRaw.published_at, OpinionRaw.collected_at)))
                .join(OpinionCleaned, OpinionCleaned.raw_id == OpinionRaw.id)
                .filter(OpinionCleaned.sentiment_label.isnot(None))
                .distinct()
                .all()
            )
            existing_dates = set()
            for (d,) in dates:
                if d is None:
                    continue
                d_str = str(d)
                report_count = (
                    db.query(func.count(Report.id))
                    .filter(
                        Report.type == "daily",
                        Report.title.contains(d_str),
                    )
                    .scalar()
                )
                if not report_count:
                    existing_dates.add(d_str)
            return sorted(existing_dates)
        finally:
            db.close()
    except Exception:
        return []


def _get_unreported_weeks() -> list[tuple[str, str]]:
    """
    查询有已分析数据但没有周报覆盖的周（周一~周日，基于文章发布时间）。
    返回 [(monday_str, sunday_str), ...]
    """
    try:
        from db.database import SessionLocal
        from db.models import OpinionCleaned, OpinionRaw, Report
        from sqlalchemy import func

        db = SessionLocal()
        try:
            dates = (
                db.query(func.date(func.coalesce(OpinionRaw.published_at, OpinionRaw.collected_at)))
                .join(OpinionCleaned, OpinionCleaned.raw_id == OpinionRaw.id)
                .filter(OpinionCleaned.sentiment_label.isnot(None))
                .distinct()
                .all()
            )
            unreported_weeks = set()
            for (d,) in dates:
                if d is None:
                    continue
                dt = datetime.strptime(str(d), "%Y-%m-%d")
                monday = dt - timedelta(days=dt.weekday())
                sunday = monday + timedelta(days=6)
                week_label = f"{monday.strftime('%Y-%m-%d')} ~ {sunday.strftime('%Y-%m-%d')}"
                report_count = (
                    db.query(func.count(Report.id))
                    .filter(
                        Report.type == "weekly",
                        Report.title.contains(week_label),
                    )
                    .scalar()
                )
                if not report_count:
                    unreported_weeks.add((monday.strftime("%Y-%m-%d"), sunday.strftime("%Y-%m-%d")))
            return sorted(unreported_weeks)
        finally:
            db.close()
    except Exception:
        return []


def _get_unreported_months() -> list:
    """
    查询有已分析数据但没有月报覆盖的月份（基于文章发布时间）。
    返回 [(year_month_str, start_date_str, end_date_str), ...]
    """
    try:
        from db.database import SessionLocal
        from db.models import OpinionCleaned, OpinionRaw, Report
        from sqlalchemy import func
        import calendar
        db = SessionLocal()
        try:
            dates = (
                db.query(func.date(func.coalesce(OpinionRaw.published_at, OpinionRaw.collected_at)))
                .join(OpinionCleaned, OpinionCleaned.raw_id == OpinionRaw.id)
                .filter(OpinionCleaned.sentiment_label.isnot(None))
                .distinct()
                .all()
            )
            result = set()
            for (d,) in dates:
                if d is None:
                    continue
                dt = datetime.strptime(str(d), "%Y-%m-%d")
                ym = dt.strftime("%Y-%m")
                cnt = db.query(func.count(Report.id)).filter(
                    Report.type == "monthly", Report.title.contains(ym)
                ).scalar()
                if not cnt:
                    last_day = calendar.monthrange(dt.year, dt.month)[1]
                    start_str = dt.replace(day=1).strftime("%Y-%m-%d")
                    end_str = dt.replace(day=last_day).strftime("%Y-%m-%d")
                    result.add((ym, start_str, end_str))
            return sorted(result)
        finally:
            db.close()
    except Exception:
        return []


def _has_analyzed_data() -> bool:
    """检查数据库中是否有已分析的舆情数据"""
    try:
        from db.database import SessionLocal
        from db.models import OpinionCleaned
        from sqlalchemy import func
        db = SessionLocal()
        try:
            return db.query(func.count(OpinionCleaned.id)).filter(
                OpinionCleaned.sentiment_label.isnot(None)
            ).scalar() > 0
        finally:
            db.close()
    except Exception:
        return False


def run_report_stage(config: dict) -> dict:
    """
    阶段 4：报告生成。
    1. 正常模式：日报 23:00 生成今日，周报周一 9:00 生成上周，月报1日 0:00 生成上月
    2. 测试模式 (force=True)：无条件生成日报+周报+月报
    3. 补报模式：仅补过去日/周/月（不含当期）

    返回: {"generated": list[str], "error": str|None}
    """
    stage_name = "报告"
    logger.info(f"[{stage_name}] 检查是否需要生成...")

    def _update_report_stat():
        """每生成一份报告立即更新统计"""
        with _stats_lock:
            _stats["report"] += 1

    try:
        from agent.reporter import ReporterAgent

        now = datetime.now()
        today_str = now.strftime("%Y-%m-%d")
        generated = []
        force = config.get("force_report", False)

        # ── 正常日报（时间窗口：每日 23:00-23:05 生成今日日报）──
        daily_hour = config.get("report_daily_hour", 23)
        in_daily_window = (now.hour == daily_hour and now.minute < 5)
        if force or in_daily_window:
            if not _report_exists("daily", today_str):
                logger.info(f"[{stage_name}] 生成日报: {today_str}" + (" [测试强制]" if force else ""))
                try:
                    agent = ReporterAgent()
                    today_dt = datetime.strptime(today_str, "%Y-%m-%d")
                    today_end = today_dt.replace(hour=23, minute=59, second=59)
                    md = agent.generate("daily", today_dt, today_end)
                    generated.append(f"日报 {today_str} ({len(md)} 字符)")
                    _update_report_stat()
                except Exception as e:
                    logger.error(f"[{stage_name}] 日报生成失败: {e}")

        # ── 正常周报（时间窗口：周日 23:00-23:05，本周数据完整）──
        in_weekly_window = (now.weekday() == 6 and now.hour == 23 and now.minute < 5)
        if force or in_weekly_window:
            monday = (now - timedelta(days=now.weekday())).strftime("%Y-%m-%d")
            sunday = now.strftime("%Y-%m-%d")
            week_label = f"{monday} ~ {sunday}"
            if not _report_exists("weekly", week_label):
                logger.info(f"[{stage_name}] 生成周报: {week_label}" + (" [测试强制]" if force else ""))
                try:
                    agent = ReporterAgent()
                    week_start = datetime.strptime(monday, "%Y-%m-%d")
                    week_end = datetime.strptime(sunday, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
                    md = agent.generate("weekly", week_start, week_end)
                    generated.append(f"周报 {week_label} ({len(md)} 字符)")
                    _update_report_stat()
                except Exception as e:
                    logger.error(f"[{stage_name}] 周报生成失败: {e}")

        # ── 正常月报（时间窗口：每月 1 日 0:00-0:05 生成上月月报）──
        in_monthly_window = (now.day == 1 and now.hour == 0 and now.minute < 5)
        if force or in_monthly_window:
            last_month = (now.replace(day=1) - timedelta(days=1))
            ym = last_month.strftime("%Y-%m")
            if not _report_exists("monthly", ym):
                logger.info(f"[{stage_name}] 生成月报: {ym}" + (" [测试强制]" if force else ""))
                try:
                    agent = ReporterAgent()
                    start_dt = last_month.replace(day=1)
                    end_dt = last_month
                    md = agent.generate("monthly", start_dt, end_dt)
                    generated.append(f"月报 {ym} ({len(md)} 字符)")
                    _update_report_stat()
                except Exception as e:
                    logger.error(f"[{stage_name}] 月报生成失败: {e}")

        # ── 补报：仅补充过去日/周/月（不含当期）──
        unreported_days = [d for d in _get_unreported_days() if d < today_str]
        unreported_weeks = _get_unreported_weeks()
        unreported_months = _get_unreported_months()
        # 不含当周
        current_monday_str = (now - timedelta(days=now.weekday())).strftime("%Y-%m-%d")
        unreported_weeks = [(m, s) for m, s in unreported_weeks if m < current_monday_str]
        # 不含当月
        current_ym = now.strftime("%Y-%m")
        unreported_months = [(ym, s, e) for ym, s, e in unreported_months if ym < current_ym]
        logger.debug(f"[{stage_name}] 补报扫描: {len(unreported_days)}日 {len(unreported_weeks)}周 {len(unreported_months)}月")

        if unreported_days and _has_analyzed_data():
            for day_str in unreported_days[-5:]:
                if _stop_event.is_set():
                    break
                if _report_exists("daily", day_str):
                    continue
                logger.info(f"[{stage_name}] 🔄 补报日报: {day_str}")
                try:
                    agent = ReporterAgent()
                    day_dt = datetime.strptime(day_str, "%Y-%m-%d")
                    day_end = day_dt.replace(hour=23, minute=59, second=59)
                    md = agent.generate("daily", day_dt, day_end)
                    generated.append(f"补报日报 {day_str} ({len(md)} 字符)")
                    _update_report_stat()
                except Exception as e:
                    logger.error(f"[{stage_name}] 补报日报 {day_str} 失败: {e}")

        if unreported_weeks and _has_analyzed_data():
            # 最多补报 1 周
            for mon_str, sun_str in unreported_weeks[-1:]:
                if _stop_event.is_set():
                    break
                week_label = f"{mon_str} ~ {sun_str}"
                if _report_exists("weekly", week_label):
                    continue
                logger.info(f"[{stage_name}] 🔄 补报周报: {week_label}")
                try:
                    agent = ReporterAgent()
                    mon_dt = datetime.strptime(mon_str, "%Y-%m-%d")
                    sun_dt = datetime.strptime(sun_str, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
                    md = agent.generate("weekly", mon_dt, sun_dt)
                    generated.append(f"补报周报 {week_label} ({len(md)} 字符)")
                    _update_report_stat()
                except Exception as e:
                    logger.error(f"[{stage_name}] 补报周报 {week_label} 失败: {e}")

        # ── 补报：月报 ──
        if unreported_months and _has_analyzed_data():
            for ym, start_str, end_str in unreported_months[-1:]:
                if _stop_event.is_set():
                    break
                if _report_exists("monthly", ym):
                    continue
                logger.info(f"[{stage_name}] 🔄 补报月报: {ym}")
                try:
                    agent = ReporterAgent()
                    start_dt = datetime.strptime(start_str, "%Y-%m-%d")
                    end_dt = datetime.strptime(end_str, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
                    md = agent.generate("monthly", start_dt, end_dt)
                    generated.append(f"补报月报 {ym} ({len(md)} 字符)")
                    _update_report_stat()
                except Exception as e:
                    logger.error(f"[{stage_name}] 补报月报 {ym} 失败: {e}")

        if not generated:
            logger.debug(f"[{stage_name}] 无需生成报告")
        else:
            logger.info(f"[{stage_name}] 完成: {', '.join(generated)}")

        return {"generated": generated, "error": None}

    except Exception as e:
        logger.error(f"[{stage_name}] 异常:\n{traceback.format_exc()}")
        return {"generated": [], "error": str(e)}


# ═══════════════════════════════════════════════════════════════
# 四个独立线程
# ═══════════════════════════════════════════════════════════════

def _collector_loop(config: dict):
    """采集线程：定时执行实时采集"""
    logger.info("[采集线程] 启动")
    poll = config.get("poll_interval", 60)

    while not _stop_event.is_set():
        try:
            result = run_collect_realtime(config)
            with _stats_lock:
                _stats["iteration"] += 1
                if result.get("error"):
                    _stats["errors"] += 1
                else:
                    _stats["collect"] += 1
        except Exception as e:
            logger.error(f"[采集线程] 异常: {e}")
            with _stats_lock:
                _stats["errors"] += 1

        # 分段 sleep 以响应退出信号
        _stop_event.wait(timeout=poll)

    logger.info("[采集线程] 已退出")


def _analyzer_loop(config: dict):
    """分析线程：轮询未分析数据，无数据则等待"""
    logger.info("[分析线程] 启动")
    poll = config.get("poll_interval", 60)

    while not _stop_event.is_set():
        try:
            result = run_analyze_stage(config)
            with _stats_lock:
                _stats["analyze"] += result.get("analyzed", 0)
                _stats["errors"] += result.get("errors", 0)

            # 无数据 → 等待；有数据 → 立即再查（可能还有更多）
            if result.get("analyzed", 0) == 0:
                _stop_event.wait(timeout=poll)
            # 有数据继续循环，但检查退出信号
        except Exception as e:
            logger.error(f"[分析线程] 异常: {e}")
            with _stats_lock:
                _stats["errors"] += 1
            _stop_event.wait(timeout=poll)

    logger.info("[分析线程] 已退出")


def _alerter_loop(config: dict):
    """预警线程：轮询已分析未预警数据，无数据则等待"""
    logger.info("[预警线程] 启动")
    poll = config.get("poll_interval", 60)

    while not _stop_event.is_set():
        try:
            result = run_alert_stage(config)
            with _stats_lock:
                _stats["alert"] += result.get("alerted", 0)
                _stats["errors"] += result.get("errors", 0)

            if result.get("alerted", 0) == 0 and result.get("skipped", 0) == 0:
                _stop_event.wait(timeout=poll)
        except Exception as e:
            logger.error(f"[预警线程] 异常: {e}")
            with _stats_lock:
                _stats["errors"] += 1
            _stop_event.wait(timeout=poll)

    logger.info("[预警线程] 已退出")


def _reporter_loop(config: dict):
    """报告线程：检查时间窗口 + 补报未覆盖数据"""
    logger.info("[报告线程] 启动")
    poll = config.get("poll_interval", 60)

    while not _stop_event.is_set():
        try:
            result = run_report_stage(config)
            if result.get("error"):
                with _stats_lock:
                    _stats["errors"] += 1

            _stop_event.wait(timeout=poll)
        except Exception as e:
            logger.error(f"[报告线程] 异常: {e}")
            with _stats_lock:
                _stats["errors"] += 1
            _stop_event.wait(timeout=poll)

    logger.info("[报告线程] 已退出")


# ═══════════════════════════════════════════════════════════════
# 主入口
# ═══════════════════════════════════════════════════════════════

def _print_banner():
    print()
    print("╔══════════════════════════════════════════════════════╗")
    print("║     🛰️  舆情风险监测平台 — 全自动流水线 (4线程)     ║")
    print("║     采集 → 分析 → 预警 → 报告  并行运行             ║")
    print("╚══════════════════════════════════════════════════════╝")
    print()


def _print_status():
    """打印当前统计"""
    with _stats_lock:
        s = dict(_stats)
    now = datetime.now().strftime("%H:%M:%S")
    parts = [f"[{now}]"]
    parts.append(f"采集:{s['collect']}")
    parts.append(f"分析:{s['analyze']}")
    parts.append(f"预警:{s['alert']}")
    parts.append(f"报告:{s['report']}")
    if s["errors"]:
        parts.append(f"异常:{s['errors']}")
    print(" │ ".join(parts))


def _status_reporter(poll_interval: int):
    """定期打印状态的后台线程"""
    while not _stop_event.is_set():
        _print_status()
        _stop_event.wait(timeout=max(poll_interval, 30))


def run_pipeline(
    enable_collect: bool = True,
    enable_analyze: bool = True,
    enable_alert: bool = True,
    enable_report: bool = True,
    poll_interval: int = 60,
    once: bool = False,
    company: Optional[str] = None,
    history: bool = False,
    history_days: int = 7,
    history_max: int = 20,
):
    """
    启动全自动流水线（4 线程并行）。

    参数:
        enable_collect: 启用采集阶段
        enable_analyze: 启用分析阶段
        enable_alert: 启用预警阶段
        enable_report: 启用报告阶段
        poll_interval: 轮询间隔（秒）
        once: 单次测试模式
        company: 目标公司名
        history: 仅执行一次历史采集
        history_days: 历史采集回溯天数
        history_max: 历史采集最大条数
    """
    config = {
        "company": company,
        "poll_interval": poll_interval,
        "analyze_batch_size": 20,
        "alert_batch_size": 50,
        "report_daily_hour": 8,
        "force_report": once,
        "history_days": history_days,
        "history_max_items": history_max,
    }

    # ── 历史采集模式（仅执行一次）──
    if history:
        _print_banner()
        logger.info("=" * 60)
        logger.info(f"执行历史采集: 往前 {history_days} 天")
        if company:
            logger.info(f"  目标公司: {company}")
        logger.info("=" * 60)

        result = run_collect_historical(config)
        if result.get("error"):
            logger.error(f"历史采集失败: {result['error']}")
        else:
            logger.info(f"历史采集完成: {result.get('reply', '')[:300]}")
        return

    # ── 重置全局状态 ──
    _stop_event.clear()
    with _stats_lock:
        for k in _stats:
            _stats[k] = 0

    _print_banner()
    logger.info("=" * 60)
    logger.info("流水线启动（4 线程并行模式）")
    logger.info(f"  采集: {'✅' if enable_collect else '❌'}  "
                f"分析: {'✅' if enable_analyze else '❌'}  "
                f"预警: {'✅' if enable_alert else '❌'}  "
                f"报告: {'✅' if enable_report else '❌'}")
    logger.info(f"  轮询间隔: {poll_interval}s  |  "
                f"模式: {'单次测试 (强制报告)' if once else '持续运行'}")
    if company:
        logger.info(f"  目标公司: {company}")
    logger.info(f"  日志目录: logs/")
    logger.info("=" * 60)

    # ── 启动各线程 ──
    threads = []

    if enable_collect:
        t = threading.Thread(target=_collector_loop, args=(config,), daemon=True, name="Collector")
        t.start()
        threads.append(t)

    if enable_analyze:
        t = threading.Thread(target=_analyzer_loop, args=(config,), daemon=True, name="Analyzer")
        t.start()
        threads.append(t)

    if enable_alert:
        t = threading.Thread(target=_alerter_loop, args=(config,), daemon=True, name="Alerter")
        t.start()
        threads.append(t)

    if enable_report:
        t = threading.Thread(target=_reporter_loop, args=(config,), daemon=True, name="Reporter")
        t.start()
        threads.append(t)

    # 状态打印线程
    t_status = threading.Thread(target=_status_reporter, args=(poll_interval,), daemon=True, name="Status")
    t_status.start()

    logger.info(f"已启动 {len(threads)} 个工作线程")

    # ── 单次模式：等待一段时间后退出 ──
    if once:
        logger.info("单次测试模式 — 等待各阶段完成...")
        # 等待最多 poll_interval * 2 秒让各阶段执行
        wait_time = min(poll_interval * 2, 120)
        time.sleep(wait_time)
        _stop_event.set()
        logger.info("单次测试完成，发送退出信号")
    else:
        # ── 持续模式：等待退出信号 ──
        try:
            while not _stop_event.is_set():
                time.sleep(1)
        except KeyboardInterrupt:
            _stop_event.set()

    # ── 等待线程退出 ──
    logger.info("等待各线程退出...")
    for t in threads + [t_status]:
        t.join(timeout=5)

    _print_status()
    logger.info("流水线已停止")


# ═══════════════════════════════════════════════════════════════
# CLI 入口
# ═══════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="舆情风险监测平台 — 4 线程并行流水线",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python run_pipeline.py                        # 全流程持续运行
  python run_pipeline.py --once                 # 单次全流程（强制报告）
  python run_pipeline.py --no-collect           # 跳过采集（仅分析+预警+报告）
  python run_pipeline.py --no-report            # 跳过报告
  python run_pipeline.py --interval 30          # 每 30 秒轮询
  python run_pipeline.py --company 比亚迪        # 指定目标公司
  python run_pipeline.py --history              # 执行一次历史采集（7天）
  python run_pipeline.py --history --history-days 14  # 历史采集14天
        """,
    )
    parser.add_argument("--no-collect", action="store_true", help="跳过采集阶段")
    parser.add_argument("--no-analyze", action="store_true", help="跳过分析阶段")
    parser.add_argument("--no-alert", action="store_true", help="跳过预警阶段")
    parser.add_argument("--no-report", action="store_true", help="跳过报告阶段")
    parser.add_argument("--once", action="store_true", help="单次测试模式（无视时间窗口，强制生成报告）")
    parser.add_argument("--interval", type=int, default=60, help="轮询间隔（秒），默认 60")
    parser.add_argument("--company", type=str, default=None, help="目标公司名称")
    parser.add_argument("--history", action="store_true", help="执行一次历史采集（往前 N 天）")
    parser.add_argument("--history-days", type=int, default=7, dest="history_days",
                        help="历史采集天数（默认 7）")
    parser.add_argument("--history-max", type=int, default=20, dest="history_max",
                        help="历史采集最大条数（默认 20）")
    args = parser.parse_args()

    run_pipeline(
        enable_collect=not args.no_collect,
        enable_analyze=not args.no_analyze,
        enable_alert=not args.no_alert,
        enable_report=not args.no_report,
        poll_interval=args.interval,
        once=args.once,
        company=args.company,
        history=args.history,
        history_days=args.history_days,
        history_max=args.history_max,
    )


if __name__ == "__main__":
    main()
