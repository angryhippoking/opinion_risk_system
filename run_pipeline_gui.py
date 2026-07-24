"""
舆情风险监测平台 — 全自动流水线 GUI（4 线程并行版）
===================================================

双击即可运行，采集 → 分析 → 预警 → 报告 四阶段并行可视化。

使用方式:
    python run_pipeline_gui.py
"""

import sys
import os
import json
import time
import threading
from pathlib import Path
from datetime import datetime, timedelta

os.chdir(Path(__file__).resolve().parent)
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox

from dotenv import load_dotenv
load_dotenv()

# 预加载 web_tools 模块，避免首次点击启动时因延迟导入导致 GUI 卡顿
from agent.tools.web_tools import (
    request_stop, reset_stop, _check_stop,
    set_progress_callback, clear_progress_callback,
)

# ── 配色方案 ──────────────────────────────────────────────────
C = {
    "bg0":      "#16161e",
    "bg1":      "#1e1e2a",
    "bg2":      "#2a2a3a",
    "fg0":      "#e2e2f0",
    "fg1":      "#9da0b8",
    "blue":     "#7aa2f7",
    "green":    "#9ece6a",
    "red":      "#f7768e",
    "orange":   "#e0af68",
    "yellow":   "#e5c076",
    "purple":   "#bb9af7",
    "border":   "#3b3b52",
    "sel":      "#364a82",
    "heading":  "#1f2335",
    "card_bg":  "#1e1e2a",
}
FONT_UI    = ("Microsoft YaHei UI", 9)
FONT_BOLD  = ("Microsoft YaHei UI", 9, "bold")
FONT_TITLE = ("Microsoft YaHei UI", 12, "bold")
FONT_MONO  = ("Cascadia Code", 9)
FONT_STAT  = ("Microsoft YaHei UI", 14, "bold")
FONT_SMALL = ("Microsoft YaHei UI", 7)


# ═══════════════════════════════════════════════════════════════
# 流水线引擎（4 线程并行）
# ═══════════════════════════════════════════════════════════════

class PipelineEngine:
    """后台流水线引擎，4 阶段各运行在独立线程中"""

    def __init__(self):
        self.running = False
        self._threads = []
        self._lock = threading.Lock()

        # 各阶段开关
        self.enable_collect = True
        self.enable_analyze = True
        self.enable_alert   = True
        self.enable_report  = True
        self.poll_interval  = 60
        self.once_mode      = False
        self.company        = None

        # 累计统计
        self.stats = {
            "collect":  0,
            "analyze":  0,
            "alert":    0,
            "report":   0,
            "errors":   0,
            "iteration": 0,
        }

        # 各阶段状态: "idle" / "running" / "waiting" / "error"
        self._stage_status = {
            "collect": "idle",
            "analyze": "idle",
            "alert":   "idle",
            "report":  "idle",
        }

        # 回调
        self.on_log    = None
        self.on_stats  = None
        self.on_status = None
        self.on_stage_status = None

    def set_on_log(self, cb):
        self.on_log = cb
    def set_on_stats(self, cb):
        self.on_stats = cb
    def set_on_status(self, cb):
        self.on_status = cb
    def set_on_stage_status(self, cb):
        self.on_stage_status = cb

    def _log(self, level: str, stage: str, msg: str):
        if self.on_log:
            self.on_log(level, stage, msg)

    def _update_stats(self):
        if self.on_stats:
            self.on_stats(dict(self.stats))

    def _update_status(self, text: str):
        if self.on_status:
            self.on_status(text)

    def _update_stage_status(self, stage: str, status: str):
        with self._lock:
            self._stage_status[stage] = status
        if self.on_stage_status:
            self.on_stage_status(stage, status)

    def start(self):
        if self.running:
            return

        # 上次 stop() 后的旧线程：不做 join（会阻塞 GUI），直接清理引用
        if self._threads:
            alive = [t for t in self._threads if t.is_alive()]
            if alive:
                self._log("INFO", "流水线", f"清除 {len(alive)} 个旧线程引用 ({[t.name for t in alive]})，旧线程将在当前操作完成后自然退出")
            self._threads.clear()

        self.running = True
        self._update_status("▶ 流水线运行中")
        reset_stop()

        # 启动 4 个工作线程
        if self.enable_collect:
            t = threading.Thread(target=self._collector_loop, daemon=True, name="Collector")
            t.start()
            self._threads.append(t)

        if self.enable_analyze:
            t = threading.Thread(target=self._analyzer_loop, daemon=True, name="Analyzer")
            t.start()
            self._threads.append(t)

        if self.enable_alert:
            t = threading.Thread(target=self._alerter_loop, daemon=True, name="Alerter")
            t.start()
            self._threads.append(t)

        if self.enable_report:
            t = threading.Thread(target=self._reporter_loop, daemon=True, name="Reporter")
            t.start()
            self._threads.append(t)

        self._log("INFO", "流水线", f"已启动 {len(self._threads)} 个工作线程")

    def stop(self):
        self.running = False
        # 通知采集工具立即中断
        request_stop()

        # 短暂等待（让已在 _check_stop() 中的线程有时间抛出 SystemExit）
        time.sleep(0.5)

        exited = [t for t in self._threads if not t.is_alive()]
        alive  = [t for t in self._threads if t.is_alive()]
        self._threads = alive  # 保留仍在运行的引用

        # 直接更新状态（不用 root.after，确保在 stop() 返回前显示）
        self._update_status("⏸ 流水线已停止")

        if alive:
            alive_names = [t.name for t in alive]
            exited_names = [t.name for t in exited] or ["(无)"]
            self._log("INFO", "流水线",
                      f"已手动停止 — 已退出: {', '.join(exited_names)} | "
                      f"运行中: {', '.join(alive_names)}（当前操作完成后自动终止）")
        else:
            self._log("INFO", "流水线", "已手动停止 — 全部线程已退出")

        # ⚠️ 不在这里 reset_stop()！标志保持 True 直到下次 start()。

    def reset_stats(self):
        with self._lock:
            for k in self.stats:
                self.stats[k] = 0
            for k in self._stage_status:
                self._stage_status[k] = "idle"
        self._update_stats()

    # ── 采集线程 ──────────────────────────────────────────────

    def _collector_loop(self):
        self._update_stage_status("collect", "running")
        poll = self.poll_interval
        self._collect_signaled = False

        while self.running:
            self._update_stage_status("collect", "running")
            if not self.running:
                break
            self._log("INFO", "采集", "实时采集开始...")
            self._log("INFO", "采集", "Agent 思考搜索策略中...（约 3-10 秒后开始搜索）")
            # 本轮成功保存计数（闭包变量，回调中累加）
            saved_this_round = [0]

            def on_progress(stage: str, detail: str):
                self._log("INFO", f"采集·{stage}", detail)
                # 成功保存时实时更新计数
                if stage == "save" and detail.startswith("✅"):
                    saved_this_round[0] += 1
                    with self._lock:
                        self.stats["collect"] += 1
                    self._update_stats()

            try:
                set_progress_callback(on_progress)
                try:
                    from agent.collector import CollectorAgent
                    agent = CollectorAgent()
                    result = agent.realtime_collect(company_name=self.company)
                finally:
                    clear_progress_callback()

                if "error" in result:
                    with self._lock:
                        self.stats["errors"] += 1
                    self._log("ERROR", "采集", f"失败: {result['error']}")
                    self._update_stage_status("collect", "error")
                else:
                    reply = result.get("reply", "")[:200]
                    self._log("INFO", "采集",
                              f"本轮完成: 保存 {saved_this_round[0]} 篇 — {reply}")
                    with self._lock:
                        self.stats["iteration"] += 1
            except SystemExit as e:
                self._log("INFO", "采集", f"已响应停止信号 (本轮已存 {saved_this_round[0]} 篇)")
                self._update_stage_status("collect", "idle")
                self._collect_signaled = True
                break  # 退出 while 循环
            except Exception as e:
                import traceback
                with self._lock:
                    self.stats["errors"] += 1
                self._log("ERROR", "采集", f"异常:\n{traceback.format_exc()}")
                self._update_stage_status("collect", "error")

            self._update_stats()

            # 等待下一轮
            self._update_stage_status("collect", "waiting")
            for _ in range(poll):
                if not self.running:
                    break
                time.sleep(1)

        self._update_stage_status("collect", "idle")
        if not self._collect_signaled:
            self._log("INFO", "采集", "已响应停止信号")

    # ── 分析线程 ──────────────────────────────────────────────

    def _analyzer_loop(self):
        poll = self.poll_interval

        while self.running:
            self._update_stage_status("analyze", "running")
            try:
                from db.crud import get_unanalyzed
                opinions = get_unanalyzed(limit=20)

                if not opinions:
                    self._log("DEBUG", "分析", "无待分析数据，等待...")
                    self._update_stage_status("analyze", "waiting")
                    for _ in range(poll):
                        if not self.running:
                            break
                        time.sleep(1)
                    continue

                self._log("INFO", "分析", f"发现 {len(opinions)} 条待分析")
                from agent.analyzer import AnalyzerAgent
                agent = AnalyzerAgent(use_knowledge_base=True, temperature=0.1)

                ok = 0
                _cs = _check_stop  # 本地别名
                for i, op in enumerate(opinions):
                    if not self.running:
                        break
                    _cs()  # 响应停止信号
                    try:
                        self._log("DEBUG", "分析", f"#{op.id} [{i+1}/{len(opinions)}] 分析中... {(op.text or '')[:50]}")
                        agent.analyze_and_save(op.text, db_opinion=op)
                        ok += 1
                    except Exception as e:
                        with self._lock:
                            self.stats["errors"] += 1
                        self._log("ERROR", "分析", f"opinion_id={op.id} 失败: {e}")

                with self._lock:
                    self.stats["analyze"] += ok
                self._log("INFO", "分析", f"完成: {ok}/{len(opinions)} 条")
                self._update_stats()
                # 有数据 → 立刻继续，不等待

            except SystemExit:
                self._update_stage_status("analyze", "idle")
                break
            except Exception as e:
                import traceback
                with self._lock:
                    self.stats["errors"] += 1
                self._log("ERROR", "分析", f"异常:\n{traceback.format_exc()}")
                self._update_stage_status("analyze", "error")
                for _ in range(poll):
                    if not self.running:
                        break
                    time.sleep(1)

        self._update_stage_status("analyze", "idle")
        self._log("INFO", "分析", "已响应停止信号")

    # ── 预警线程 ──────────────────────────────────────────────

    def _alerter_loop(self):
        poll = self.poll_interval

        while self.running:
            self._update_stage_status("alert", "running")
            try:
                from db.database import SessionLocal
                from db.models import OpinionCleaned, Alert

                db = SessionLocal()
                try:
                    alerted_sub = db.query(Alert.opinion_id).distinct().subquery()
                    opinions = (
                        db.query(OpinionCleaned)
                        .filter(
                            OpinionCleaned.sentiment_label.isnot(None),
                            ~OpinionCleaned.id.in_(alerted_sub),
                        )
                        .order_by(OpinionCleaned.analyzed_at.desc())
                        .limit(50)
                        .all()
                    )
                finally:
                    db.close()

                if not opinions:
                    self._log("DEBUG", "预警", "无待评估数据，等待...")
                    self._update_stage_status("alert", "waiting")
                    for _ in range(poll):
                        if not self.running:
                            break
                        time.sleep(1)
                    continue

                self._log("INFO", "预警", f"发现 {len(opinions)} 条待评估")
                from agent.alerter import AlertAgent
                alerter = AlertAgent(use_llm_enhance=False, auto_save=True)

                alerted = 0
                skipped = 0
                _cs = _check_stop  # 本地别名
                for i, op in enumerate(opinions):
                    if not self.running:
                        break
                    _cs()  # 响应停止信号
                    try:
                        entities = None
                        if op.entities:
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
                            self._log("INFO", "预警",
                                      f"🔴{alert['level']} [{i+1}/{len(opinions)}] opinion_id={op.id} | {alert.get('title', '')[:40]}")
                        else:
                            skipped += 1
                            self._log("DEBUG", "预警", f"⏭ [{i+1}/{len(opinions)}] opinion_id={op.id} 低风险，跳过")
                            # 标记已评估，避免下一轮重复查询
                            try:
                                from db.crud import mark_alert_skipped
                                mark_alert_skipped(op.id)
                            except Exception:
                                pass
                    except Exception as e:
                        with self._lock:
                            self.stats["errors"] += 1
                        self._log("ERROR", "预警", f"opinion_id={op.id} 失败: {e}")

                with self._lock:
                    self.stats["alert"] += alerted
                self._log("INFO", "预警", f"完成: 触发 {alerted} 条预警, 跳过 {skipped} 条（低风险）")
                self._update_stats()

            except SystemExit:
                self._update_stage_status("alert", "idle")
                break
            except Exception as e:
                import traceback
                with self._lock:
                    self.stats["errors"] += 1
                self._log("ERROR", "预警", f"异常:\n{traceback.format_exc()}")
                self._update_stage_status("alert", "error")
                for _ in range(poll):
                    if not self.running:
                        break
                    time.sleep(1)

        self._update_stage_status("alert", "idle")
        self._log("INFO", "预警", "已响应停止信号")

    # ── 报告线程 ──────────────────────────────────────────────

    def _reporter_loop(self):
        poll = self.poll_interval

        while self.running:
            self._update_stage_status("report", "running")
            try:
                _cs = _check_stop  # 本地别名
                now = datetime.now()
                today_str = now.strftime("%Y-%m-%d")
                force = self.once_mode

                # 日报（每日 23:00-23:05）
                _cs()
                in_daily_window = (now.hour == 23 and now.minute < 5)
                if force or in_daily_window:
                    if not self._report_exists("daily", today_str):
                        self._log("INFO", "报告", f"生成日报: {today_str}" + (" [测试强制]" if force else ""))
                        try:
                            from agent.reporter import ReporterAgent
                            agent = ReporterAgent()
                            td = datetime.strptime(today_str, "%Y-%m-%d")
                            md = agent.generate("daily", td, td.replace(hour=23, minute=59, second=59))
                            with self._lock:
                                self.stats["report"] += 1
                            self._update_stats()
                            self._log("INFO", "报告", f"日报完成 ({len(md)} 字符)")
                        except Exception as e:
                            self._log("ERROR", "报告", f"日报失败: {e}")

                # 周报（周日 23:00-23:05）
                in_weekly_window = (now.weekday() == 6 and now.hour == 23 and now.minute < 5)
                if force or in_weekly_window:
                    monday = (now - timedelta(days=now.weekday())).strftime("%Y-%m-%d")
                    sunday = now.strftime("%Y-%m-%d")
                    week_label = f"{monday} ~ {sunday}"
                    if not self._report_exists("weekly", week_label):
                        self._log("INFO", "报告", f"生成周报: {week_label}" + (" [测试强制]" if force else ""))
                        try:
                            from agent.reporter import ReporterAgent
                            agent = ReporterAgent()
                            week_start = datetime.strptime(monday, "%Y-%m-%d")
                            week_end = datetime.strptime(sunday, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
                            md = agent.generate("weekly", week_start, week_end)
                            with self._lock:
                                self.stats["report"] += 1
                            self._update_stats()
                            self._log("INFO", "报告", f"周报完成 ({len(md)} 字符)")
                        except Exception as e:
                            self._log("ERROR", "报告", f"周报失败: {e}")

                # 月报（每月 1 日 0:00-0:05，生成上月月报）
                in_monthly_window = (now.day == 1 and now.hour == 0 and now.minute < 5)
                if force or in_monthly_window:
                    last_month = (now.replace(day=1) - timedelta(days=1))
                    ym = last_month.strftime("%Y-%m")
                    if not self._report_exists("monthly", ym):
                        self._log("INFO", "报告", f"生成月报: {ym}" + (" [测试强制]" if force else ""))
                        try:
                            from agent.reporter import ReporterAgent
                            agent = ReporterAgent()
                            md = agent.generate("monthly", last_month.replace(day=1), last_month)
                            with self._lock:
                                self.stats["report"] += 1
                            self._update_stats()
                            self._log("INFO", "报告", f"月报完成 ({len(md)} 字符)")
                        except Exception as e:
                            self._log("ERROR", "报告", f"月报失败: {e}")

                # ── 补报：仅补过去日/周/月（不含当期）──
                unreported_days = [d for d in self._get_unreported_days() if d < today_str]
                unreported_weeks = self._get_unreported_weeks()
                unreported_months = self._get_unreported_months()
                current_monday_str = (now - timedelta(days=now.weekday())).strftime("%Y-%m-%d")
                unreported_weeks = [(m, s) for m, s in unreported_weeks if m < current_monday_str]
                current_ym = now.strftime("%Y-%m")
                unreported_months = [(ym, s, e) for ym, s, e in unreported_months if ym < current_ym]
                self._log("DEBUG", "报告",
                          f"补报扫描: {len(unreported_days)} 日 {len(unreported_weeks)} 周 {len(unreported_months)} 月")
                if unreported_days and self._has_analyzed_data():
                    for day_str in unreported_days[-5:]:
                        if not self.running:
                            break
                        if self._report_exists("daily", day_str):
                            continue
                        self._log("INFO", "报告", f"🔄 补报日报: {day_str}")
                        try:
                            from agent.reporter import ReporterAgent
                            agent = ReporterAgent()
                            day_dt = datetime.strptime(day_str, "%Y-%m-%d")
                            day_end = day_dt.replace(hour=23, minute=59, second=59)
                            md = agent.generate("daily", day_dt, day_end)
                            with self._lock:
                                self.stats["report"] += 1
                            self._update_stats()
                            self._log("INFO", "报告", f"补报日报完成 ({len(md)} 字符)")
                        except Exception as e:
                            self._log("ERROR", "报告", f"补报日报 {day_str} 失败: {e}")

                if unreported_weeks and self._has_analyzed_data():
                    for mon_str, sun_str in unreported_weeks[-1:]:
                        if not self.running:
                            break
                        week_label = f"{mon_str} ~ {sun_str}"
                        if self._report_exists("weekly", week_label):
                            continue
                        self._log("INFO", "报告", f"🔄 补报周报: {week_label}")
                        try:
                            from agent.reporter import ReporterAgent
                            agent = ReporterAgent()
                            mon_dt = datetime.strptime(mon_str, "%Y-%m-%d")
                            sun_dt = datetime.strptime(sun_str, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
                            md = agent.generate("weekly", mon_dt, sun_dt)
                            with self._lock:
                                self.stats["report"] += 1
                            self._update_stats()
                            self._log("INFO", "报告", f"补报周报完成 ({len(md)} 字符)")
                        except Exception as e:
                            self._log("ERROR", "报告", f"补报周报 {week_label} 失败: {e}")

                # ── 补报：月报 ──
                if unreported_months and self._has_analyzed_data():
                    for ym, start_str, end_str in unreported_months[-1:]:
                        if not self.running:
                            break
                        if self._report_exists("monthly", ym):
                            continue
                        self._log("INFO", "报告", f"🔄 补报月报: {ym}")
                        try:
                            from agent.reporter import ReporterAgent
                            agent = ReporterAgent()
                            start_dt = datetime.strptime(start_str, "%Y-%m-%d")
                            end_dt = datetime.strptime(end_str, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
                            md = agent.generate("monthly", start_dt, end_dt)
                            with self._lock:
                                self.stats["report"] += 1
                            self._update_stats()
                            self._log("INFO", "报告", f"补报月报完成 ({len(md)} 字符)")
                        except Exception as e:
                            self._log("ERROR", "报告", f"补报月报 {ym} 失败: {e}")

            except SystemExit:
                self._update_stage_status("report", "idle")
                break
            except Exception as e:
                import traceback
                with self._lock:
                    self.stats["errors"] += 1
                self._log("ERROR", "报告", f"异常:\n{traceback.format_exc()}")
                self._update_stage_status("report", "error")

            self._update_stage_status("report", "waiting")
            for _ in range(poll):
                if not self.running:
                    break
                time.sleep(1)

        self._update_stage_status("report", "idle")
        self._log("INFO", "报告", "已响应停止信号")

    # ── 历史采集（一次性）──

    def run_historical(self, days_back: int, max_items: int = 20, on_done=None):
        """在后台线程中执行一次历史采集"""
        # 清除上一轮流水线残留的停止标志
        reset_stop()

        def _do_history():
            self._update_stage_status("collect", "running")
            self._log("INFO", "历史采集", f"开始历史采集 (往前 {days_back} 天, 上限 {max_items} 篇)...")
            self._log("INFO", "历史采集", "Agent 思考搜索策略中...（约 3-10 秒后开始搜索）")
            saved_count = [0]

            def on_progress(stage: str, detail: str):
                self._log("INFO", f"采集·{stage}", detail)
                if stage == "save" and detail.startswith("✅"):
                    saved_count[0] += 1
                    with self._lock:
                        self.stats["collect"] += 1
                    self._update_stats()

            try:
                set_progress_callback(on_progress)
                try:
                    from agent.collector import CollectorAgent
                    agent = CollectorAgent()
                    result = agent.historical_collect(company_name=self.company, days_back=days_back, max_items=max_items)
                finally:
                    clear_progress_callback()

                if "error" in result:
                    self._log("ERROR", "历史采集", f"失败: {result['error']}")
                    self._update_stage_status("collect", "error")
                else:
                    reply = result.get("reply", "")[:300]
                    self._log("INFO", "历史采集", f"实际保存 {saved_count[0]} 篇 — {reply}")
                    self._update_stats()
            except SystemExit as e:
                self._log("INFO", "历史采集", f"已响应停止信号 (已存 {saved_count[0]} 篇)")
                self._update_stage_status("collect", "idle")
            except Exception as e:
                import traceback
                self._log("ERROR", "历史采集", f"异常:\n{traceback.format_exc()}")
                self._update_stage_status("collect", "error")
            finally:
                self._update_stage_status("collect", "idle")
                if on_done:
                    on_done()

        t = threading.Thread(target=_do_history, daemon=True, name="HistoricalCollect")
        t.start()

    # ── 辅助 ──────────────────────────────────────────────────

    @staticmethod
    def _report_exists(report_type: str, label: str) -> bool:
        try:
            from db.database import SessionLocal
            from db.models import Report
            db = SessionLocal()
            try:
                return db.query(Report).filter(
                    Report.type == report_type,
                    Report.title.contains(label),
                ).count() > 0
            finally:
                db.close()
        except Exception:
            return False

    def _get_unreported_days(self) -> list:
        try:
            from db.database import SessionLocal
            from db.models import OpinionCleaned, OpinionRaw, Report
            from sqlalchemy import func
            db = SessionLocal()
            try:
                # 用文章发布时间 (opinions_raw.collected_at) 而非分析时间
                dates = (
                    db.query(func.date(func.coalesce(OpinionRaw.published_at, OpinionRaw.collected_at)))
                    .join(OpinionCleaned, OpinionCleaned.raw_id == OpinionRaw.id)
                    .filter(OpinionCleaned.sentiment_label.isnot(None))
                    .distinct()
                    .all()
                )
                self._log("DEBUG", "报告", f"扫描到 {len(dates)} 个有舆情数据的日期（按文章发布时间）")
                result = []
                for (d,) in dates:
                    if d is None:
                        continue
                    d_str = str(d)
                    cnt = db.query(func.count(Report.id)).filter(
                        Report.type == "daily", Report.title.contains(d_str)
                    ).scalar()
                    if not cnt:
                        result.append(d_str)
                return sorted(result)
            finally:
                db.close()
        except Exception as e:
            self._log("ERROR", "报告", f"扫描未覆盖日异常: {e}")
            return []

    @staticmethod
    def _get_unreported_weeks() -> list:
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
                result = set()
                for (d,) in dates:
                    if d is None:
                        continue
                    dt = datetime.strptime(str(d), "%Y-%m-%d")
                    monday = dt - timedelta(days=dt.weekday())
                    sunday = monday + timedelta(days=6)
                    wl = f"{monday.strftime('%Y-%m-%d')} ~ {sunday.strftime('%Y-%m-%d')}"
                    cnt = db.query(func.count(Report.id)).filter(
                        Report.type == "weekly", Report.title.contains(wl)
                    ).scalar()
                    if not cnt:
                        result.add((monday.strftime("%Y-%m-%d"), sunday.strftime("%Y-%m-%d")))
                return sorted(result)
            finally:
                db.close()
        except Exception:
            return []

    @staticmethod
    def _get_unreported_months() -> list:
        """查询有已分析数据但没有月报覆盖的月份。返回 [(year_month_str, start_date, end_date), ...]"""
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
                        start_dt = dt.replace(day=1).strftime("%Y-%m-%d")
                        end_dt = dt.replace(day=last_day).strftime("%Y-%m-%d")
                        result.add((ym, start_dt, end_dt))
                return sorted(result)
            finally:
                db.close()
        except Exception:
            return []

    @staticmethod
    def _has_analyzed_data() -> bool:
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


# ═══════════════════════════════════════════════════════════════
# GUI
# ═══════════════════════════════════════════════════════════════

class PipelineApp:
    def __init__(self, parent=None):
        self._embedded = parent is not None
        if self._embedded:
            self.root = parent
        else:
            self.root = tk.Tk()
            self.root.title("舆情风险监测平台 — 全自动流水线")
            self.root.geometry("1060x720")
            self.root.minsize(880, 560)
            self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.root.configure(bg=C["bg0"])
        self._setup_theme()

        self.engine = PipelineEngine()
        self.engine.set_on_log(self._on_log)
        self.engine.set_on_stats(self._on_stats)
        self.engine.set_on_status(self._on_status)
        self.engine.set_on_stage_status(self._on_stage_status)

        self._build_ui()
        self._load_config()

    def _setup_theme(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(".", background=C["bg0"], foreground=C["fg0"], font=FONT_UI)
        style.configure("TFrame", background=C["bg0"])
        style.configure("Card.TFrame", background=C["bg1"], relief="flat")
        style.configure("TLabel", background=C["bg0"], foreground=C["fg0"], font=FONT_UI)
        style.configure("Title.TLabel", font=FONT_TITLE, foreground=C["fg0"], background=C["bg0"])
        style.configure("Subtitle.TLabel", font=FONT_UI, foreground=C["fg1"], background=C["bg0"])
        style.configure("TButton", font=FONT_UI, padding=(10, 5),
                        background=C["bg2"], foreground=C["fg0"], borderwidth=0, focusthickness=0)
        style.map("TButton", background=[("active", C["border"]), ("pressed", C["sel"])])
        style.configure("Accent.TButton", font=FONT_UI, padding=(14, 6),
                        background=C["blue"], foreground=C["bg0"], borderwidth=0, focusthickness=0)
        style.map("Accent.TButton", background=[("active", "#89b4fa"), ("pressed", "#6c9cf5")])
        style.configure("Danger.TButton", font=FONT_UI, padding=(14, 6),
                        background=C["red"], foreground=C["bg0"], borderwidth=0, focusthickness=0)
        style.map("Danger.TButton", background=[("active", "#f990a2"), ("pressed", "#e55a72")])
        style.configure("Small.TButton", font=("Microsoft YaHei UI", 8), padding=(8, 3))
        style.configure("TEntry", fieldbackground=C["bg2"], foreground=C["fg0"],
                        borderwidth=1, relief="flat", insertcolor=C["fg0"])
        style.map("TEntry", fieldbackground=[("focus", C["bg2"])],
                  bordercolor=[("focus", C["blue"])])
        style.configure("TCombobox", fieldbackground=C["bg2"], foreground=C["fg0"],
                        arrowcolor=C["fg0"], borderwidth=1)
        style.map("TCombobox", fieldbackground=[("readonly", C["bg2"]), ("focus", C["bg2"])],
                  bordercolor=[("focus", C["blue"])])
        self.root.option_add("*TCombobox*Listbox*Background", C["bg2"])
        self.root.option_add("*TCombobox*Listbox*Foreground", C["fg0"])
        self.root.option_add("*TCombobox*Listbox*SelectBackground", C["sel"])
        self.root.option_add("*TCombobox*Listbox*SelectForeground", C["fg0"])
        style.configure("TSeparator", background=C["border"])
        style.configure("TCheckbutton", background=C["bg0"], foreground=C["fg0"], font=FONT_UI)
        style.map("TCheckbutton", background=[("active", C["bg0"])])
        style.configure("TScrollbar", background=C["bg1"], troughcolor=C["bg0"], borderwidth=0)

        self.root.option_add("*Text*Background", C["bg2"])
        self.root.option_add("*Text*Foreground", C["fg0"])

    # ── UI 布局 ──────────────────────────────────────────────

    def _build_ui(self):
        # === 顶部栏 ===
        topbar = ttk.Frame(self.root, style="Card.TFrame")
        topbar.pack(fill=tk.X, padx=8, pady=(8, 0))

        top_left = ttk.Frame(topbar, style="Card.TFrame")
        top_left.pack(side=tk.LEFT, padx=10, pady=8)

        ttk.Label(top_left, text="🛰 舆情风险监测平台 — 全自动流水线",
                  font=FONT_TITLE, foreground=C["blue"],
                  background=C["card_bg"]).pack(anchor=tk.W)
        ttk.Label(top_left, text="4 线程并行：采集 → 分析 → 预警 → 报告",
                  style="Subtitle.TLabel", background=C["card_bg"]).pack(anchor=tk.W)

        # 右：4 个紧凑统计卡片
        top_right = ttk.Frame(topbar, style="Card.TFrame")
        top_right.pack(side=tk.RIGHT, padx=6, pady=6)

        stage_configs = [
            ("📥", "采集", "collect", C["blue"]),
            ("🧠", "分析", "analyze", C["purple"]),
            ("🚨", "预警", "alert",   C["red"]),
            ("📊", "报告", "report",  C["green"]),
        ]

        self._stage_cards = {}
        for icon, name, key, color in stage_configs:
            card = ttk.Frame(top_right, style="Card.TFrame")
            card.pack(side=tk.LEFT, padx=3)

            inner = tk.Frame(card, bg=C["bg2"], highlightthickness=0, bd=0)
            inner.pack(padx=2, pady=2, ipadx=8, ipady=2)

            cb_row = tk.Frame(inner, bg=C["bg2"])
            cb_row.pack(anchor=tk.CENTER)

            var = tk.BooleanVar(value=True)
            cb = tk.Checkbutton(cb_row, text=f"{icon} {name}", variable=var,
                               font=("Microsoft YaHei UI", 8),
                               bg=C["bg2"], fg=color, selectcolor=C["bg2"],
                               activebackground=C["bg2"], activeforeground=color,
                               relief=tk.FLAT, bd=0, highlightthickness=0)
            cb.var = var
            cb.pack(side=tk.LEFT)

            count_label = tk.Label(inner, text="0", font=FONT_STAT,
                                   bg=C["bg2"], fg=C["fg0"])
            count_label.pack()

            # 状态指示灯
            status_label = tk.Label(inner, text="●", font=("", 6),
                                    bg=C["bg2"], fg=C["fg1"])
            status_label.pack()

            self._stage_cards[key] = {
                "frame": inner, "var": var, "count": count_label,
                "status": status_label, "name": name, "icon": icon, "color": color,
            }

        # === 控制栏（双行布局）===
        ctrl_frame = ttk.Frame(self.root)
        ctrl_frame.pack(fill=tk.X, padx=8, pady=(4, 0))

        # ── 第一行：启停 + 参数 ──
        ctrl_row1 = ttk.Frame(ctrl_frame, style="Card.TFrame")
        ctrl_row1.pack(fill=tk.X, padx=4, pady=(3, 0))

        ctrl_left = ttk.Frame(ctrl_row1, style="Card.TFrame")
        ctrl_left.pack(side=tk.LEFT, padx=4, pady=2)

        self._btn_start = ttk.Button(ctrl_left, text="▶ 启动", style="Accent.TButton",
                                     command=self._start_pipeline)
        self._btn_start.pack(side=tk.LEFT, padx=2)

        self._btn_stop = ttk.Button(ctrl_left, text="⏹ 停止", style="Danger.TButton",
                                    command=self._stop_pipeline)
        self._btn_stop.pack(side=tk.LEFT, padx=2)
        self._btn_stop.config(state=tk.DISABLED)

        ttk.Separator(ctrl_row1, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6, pady=2)

        ttk.Label(ctrl_row1, text="间隔(s):", font=FONT_UI,
                  background=C["bg1"]).pack(side=tk.LEFT, padx=(4, 2))
        self._interval_var = tk.StringVar(value="60")
        ttk.Entry(ctrl_row1, textvariable=self._interval_var, width=5).pack(side=tk.LEFT)

        ttk.Label(ctrl_row1, text="公司:", font=FONT_UI,
                  background=C["bg1"]).pack(side=tk.LEFT, padx=(8, 2))
        self._company_var = tk.StringVar()
        ttk.Entry(ctrl_row1, textvariable=self._company_var, width=12).pack(side=tk.LEFT)

        self._once_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(ctrl_row1, text="单次测试", variable=self._once_var,
                        style="TCheckbutton").pack(side=tk.LEFT, padx=8)

        # 右：操作按钮
        ctrl_right = ttk.Frame(ctrl_row1, style="Card.TFrame")
        ctrl_right.pack(side=tk.RIGHT, padx=4, pady=2)

        ttk.Button(ctrl_right, text="🔄 重置", style="Small.TButton",
                   command=self._reset_stats).pack(side=tk.RIGHT, padx=2)
        ttk.Button(ctrl_right, text="📋 日志", style="Small.TButton",
                   command=self._open_log_dir).pack(side=tk.RIGHT, padx=2)
        ttk.Button(ctrl_right, text="🗑 清屏", style="Small.TButton",
                   command=self._clear_log).pack(side=tk.RIGHT, padx=2)

        # ── 第二行：历史采集 ──
        ctrl_row2 = ttk.Frame(ctrl_frame, style="Card.TFrame")
        ctrl_row2.pack(fill=tk.X, padx=4, pady=(2, 3))

        ttk.Label(ctrl_row2, text="📥 历史采集:", font=FONT_UI,
                  background=C["bg1"]).pack(side=tk.LEFT, padx=(4, 4))
        ttk.Label(ctrl_row2, text="回溯", font=("Microsoft YaHei UI", 8),
                  background=C["bg1"], foreground=C["fg1"]).pack(side=tk.LEFT)
        self._history_days_var = tk.StringVar(value="7")
        ttk.Entry(ctrl_row2, textvariable=self._history_days_var, width=4).pack(side=tk.LEFT)
        ttk.Label(ctrl_row2, text="天", font=("Microsoft YaHei UI", 8),
                  background=C["bg1"], foreground=C["fg1"]).pack(side=tk.LEFT)

        ttk.Label(ctrl_row2, text="上限", font=("Microsoft YaHei UI", 8),
                  background=C["bg1"], foreground=C["fg1"]).pack(side=tk.LEFT, padx=(8, 0))
        self._history_max_var = tk.StringVar(value="20")
        ttk.Entry(ctrl_row2, textvariable=self._history_max_var, width=4).pack(side=tk.LEFT)
        ttk.Label(ctrl_row2, text="篇", font=("Microsoft YaHei UI", 8),
                  background=C["bg1"], foreground=C["fg1"]).pack(side=tk.LEFT)

        self._btn_history = ttk.Button(ctrl_row2, text="开始历史采集", style="Small.TButton",
                                       command=self._run_historical)
        self._btn_history.pack(side=tk.LEFT, padx=6)

        self._btn_history_stop = ttk.Button(ctrl_row2, text="⏹ 停止", style="Small.TButton",
                                            command=self._stop_historical)
        self._btn_history_stop.pack(side=tk.LEFT, padx=2)
        self._btn_history_stop.config(state=tk.DISABLED)

        self._history_running = False

        ttk.Label(ctrl_row2, text="采集今天0点往前N天的历史舆情，点击停止可中断",
                  font=("Microsoft YaHei UI", 7), foreground=C["fg1"],
                  background=C["bg1"]).pack(side=tk.LEFT, padx=4)

        # === 日志区 ===
        log_frame = ttk.Frame(self.root, style="Card.TFrame")
        log_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=(6, 0))

        self._log_area = scrolledtext.ScrolledText(
            log_frame, wrap=tk.WORD, font=FONT_MONO,
            bg=C["bg2"], fg=C["fg0"], insertbackground=C["fg0"],
            relief=tk.FLAT, borderwidth=0, highlightthickness=0,
            padx=8, pady=6,
        )
        self._log_area.pack(fill=tk.BOTH, expand=True)
        self._log_area.config(state=tk.DISABLED)

        # 颜色 tag
        self._log_area.tag_config("ts",   foreground=C["fg1"])
        self._log_area.tag_config("INFO",  foreground=C["fg0"])
        self._log_area.tag_config("DEBUG", foreground=C["fg1"])
        self._log_area.tag_config("WARN",  foreground=C["orange"])
        self._log_area.tag_config("ERROR", foreground=C["red"])
        self._log_area.tag_config("stage_collect", foreground=C["blue"])
        self._log_area.tag_config("stage_analyze", foreground=C["purple"])
        self._log_area.tag_config("stage_alert",   foreground=C["red"])
        self._log_area.tag_config("stage_report",  foreground=C["green"])
        self._log_area.tag_config("stage_pipeline",foreground=C["fg0"])

        # === 状态栏 ===
        status_frame = ttk.Frame(self.root, style="Card.TFrame")
        status_frame.pack(fill=tk.X, padx=8, pady=(4, 8))

        status_inner = ttk.Frame(status_frame, style="Card.TFrame")
        status_inner.pack(fill=tk.X, padx=6, pady=3)

        self._status_label = ttk.Label(status_inner, text="⏹ 未启动",
                                       foreground=C["fg1"], font=("Microsoft YaHei UI", 8))
        self._status_label.pack(side=tk.LEFT)

    # ── 配置读取 ──────────────────────────────────────────────

    def _load_config(self):
        config_path = Path(__file__).parent / "spider" / "collector_config.json"
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
            companies = config.get("companies", [])
            if companies:
                self._company_var.set(companies[0].get("name", ""))
        except Exception:
            pass

    # ── 启停 ──────────────────────────────────────────────────

    def _start_pipeline(self):
        self.engine.enable_collect = self._stage_cards["collect"]["var"].get()
        self.engine.enable_analyze = self._stage_cards["analyze"]["var"].get()
        self.engine.enable_alert   = self._stage_cards["alert"]["var"].get()
        self.engine.enable_report  = self._stage_cards["report"]["var"].get()

        try:
            self.engine.poll_interval = int(self._interval_var.get())
        except ValueError:
            self.engine.poll_interval = 60

        self.engine.once_mode = self._once_var.get()
        self.engine.company   = self._company_var.get().strip() or None

        self.engine.start()

        self._btn_start.config(state=tk.DISABLED)
        self._btn_stop.config(state=tk.NORMAL)

        self._append_log("INFO", "流水线", "=" * 50)
        self._append_log("INFO", "流水线",
            f"启动 4 线程 | 采集:{'✅' if self.engine.enable_collect else '❌'} "
            f"分析:{'✅' if self.engine.enable_analyze else '❌'} "
            f"预警:{'✅' if self.engine.enable_alert else '❌'} "
            f"报告:{'✅' if self.engine.enable_report else '❌'} "
            f"| 间隔:{self.engine.poll_interval}s"
            + (f" | 公司:{self.engine.company}" if self.engine.company else "")
            + (" | 单次测试" if self.engine.once_mode else "")
        )

    def _stop_pipeline(self):
        self.engine.stop()
        self._btn_start.config(state=tk.NORMAL)
        self._btn_stop.config(state=tk.DISABLED)

    def _run_historical(self):
        try:
            days = int(self._history_days_var.get())
        except ValueError:
            days = 7
        try:
            max_items = int(self._history_max_var.get())
        except ValueError:
            max_items = 20
        # 同步公司名（与 _start_pipeline 一致）
        self.engine.company = self._company_var.get().strip() or None
        self._btn_history.config(state=tk.DISABLED)
        self._btn_history_stop.config(state=tk.NORMAL)
        self._history_running = True
        self._append_log("INFO", "历史采集", f"手动触发历史采集 (往前 {days} 天, 上限 {max_items} 篇)")
        self.engine.run_historical(days, max_items, on_done=self._on_history_done)

    def _stop_historical(self):
        self._append_log("INFO", "历史采集", "手动请求停止...")
        request_stop()
        self._btn_history_stop.config(state=tk.DISABLED)

    def _on_history_done(self):
        self._history_running = False
        self.root.after(0, lambda: self._btn_history.config(state=tk.NORMAL))
        self.root.after(0, lambda: self._btn_history_stop.config(state=tk.DISABLED))

    def _on_close(self):
        self.engine.stop()
        self.root.destroy()

    def _reset_stats(self):
        self.engine.reset_stats()
        self._append_log("INFO", "流水线", "统计计数已重置")

    def _clear_log(self):
        self._log_area.config(state=tk.NORMAL)
        self._log_area.delete("1.0", tk.END)
        self._log_area.config(state=tk.DISABLED)

    def _open_log_dir(self):
        import subprocess
        log_dir = Path(__file__).parent / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.Popen(["explorer", str(log_dir)])
        except Exception:
            pass

    # ── 回调 ──────────────────────────────────────────────────

    def _on_log(self, level: str, stage: str, msg: str):
        self.root.after(0, lambda: self._append_log(level, stage, msg))

    def _on_stats(self, stats: dict):
        self.root.after(0, lambda: self._update_stage_counts(stats))

    def _on_status(self, text: str):
        self.root.after(0, lambda: self._update_status_text(text))

    def _on_stage_status(self, stage: str, status: str):
        self.root.after(0, lambda: self._update_stage_indicator(stage, status))

    # ── UI 更新 ───────────────────────────────────────────────

    def _append_log(self, level: str, stage: str, msg: str):
        self._log_area.config(state=tk.NORMAL)
        ts = datetime.now().strftime("%H:%M:%S")

        self._log_area.insert(tk.END, f"{ts} ", "ts")
        self._log_area.insert(tk.END, f"[{level:<5}] ", level)

        stage_tag_map = {
            "采集": "stage_collect", "分析": "stage_analyze",
            "预警": "stage_alert",   "报告": "stage_report",
            "流水线": "stage_pipeline", "历史采集": "stage_collect",
        }
        tag = stage_tag_map.get(stage, "stage_pipeline")
        self._log_area.insert(tk.END, f"[{stage}] ", tag)

        msg_tag = level if level in ("INFO", "DEBUG", "WARN", "ERROR") else "INFO"
        self._log_area.insert(tk.END, f"{msg}\n", msg_tag)

        self._log_area.see(tk.END)
        self._log_area.config(state=tk.DISABLED)

    def _update_stage_counts(self, stats: dict):
        self._stage_cards["collect"]["count"].config(text=str(stats.get("collect", 0)))
        self._stage_cards["analyze"]["count"].config(text=str(stats.get("analyze", 0)))
        self._stage_cards["alert"]["count"].config(text=str(stats.get("alert", 0)))
        self._stage_cards["report"]["count"].config(text=str(stats.get("report", 0)))

    def _update_stage_indicator(self, stage: str, status: str):
        """更新阶段状态指示灯"""
        if stage not in self._stage_cards:
            return
        indicator = self._stage_cards[stage]["status"]
        color_map = {
            "running": C["green"],
            "waiting": C["orange"],
            "error":   C["red"],
            "idle":    C["fg1"],
        }
        indicator.config(fg=color_map.get(status, C["fg1"]))

    def _update_status_text(self, text: str):
        self._status_label.config(text=text)


# ═══════════════════════════════════════════════════════════════
# 入口
# ═══════════════════════════════════════════════════════════════

def main():
    app = PipelineApp()
    app.root.mainloop()


if __name__ == "__main__":
    main()
