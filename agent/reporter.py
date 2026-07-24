"""
ReporterAgent — 舆情报告生成智能体

读取 opinions_cleaned + alerts 表中的数据，调用 LLM 生成
结构化的 Markdown 舆情报告（日报/周报/专项），并写入 reports 表。

使用方式:
    from agent.reporter import ReporterAgent

    agent = ReporterAgent()
    md = agent.generate("daily", time_start, time_end)
    print(md)

    # 也可传入外部筛选好的舆情列表
    md = agent.generate("weekly", time_start, time_end, opinions=my_list)
"""

from datetime import datetime
from pathlib import Path
from typing import Optional, List

from langchain_core.language_models import BaseChatModel

from agent.base import BaseAgent
from agent.prompts.reporter_prompt import (
    REPORTER_SYSTEM_PROMPT,
    build_report_prompt,
)
from agent.tools.reporter_tools import (
    query_opinions_by_timerange,
    query_alerts_by_timerange,
    save_report_to_db,
)


class ReporterAgent(BaseAgent):
    """
    舆情报告生成 Agent。

    工作流程:
        1. 接收报告类型 + 时间范围 + 舆情列表（可选）
        2. 若未传舆情列表，从 DB 按时间范围自动查询
        3. 查询同期预警数据
        4. 计算统计摘要，格式化数据
        5. 调用 LLM 生成 Markdown 报告
        6. 将报告写入 reports 表
        7. 返回 Markdown 全文

    适用场景:
        - 日报：每日舆情汇总与预警
        - 周报：7 天趋势分析与风险研判
        - 专项报告：特定事件/话题的深度分析

    使用示例:
        from datetime import datetime, timedelta

        agent = ReporterAgent(provider="deepseek", temperature=0.3)

        # 生成日报
        today = datetime.now()
        yesterday = today - timedelta(days=1)
        md = agent.generate("daily", yesterday, today)

        # 生成周报
        week_ago = today - timedelta(days=7)
        md = agent.generate("weekly", week_ago, today)

        # 传入外部舆情列表（如 API 层预筛选）
        from db.crud import get_opinions
        items, _ = get_opinions(page=1, page_size=500, risk_level="high")
        md = agent.generate("adhoc", week_ago, today, opinions=items)
    """

    VALID_TYPES = ("daily", "weekly", "monthly")

    def __init__(
        self,
        llm: Optional[BaseChatModel] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.3,
        recursion_limit: int = 15,
        name: str = "ReporterAgent",
        **kwargs,
    ):
        """
        参数:
            llm: 直接传入 LLM 实例（优先级最高）
            provider: LLM 提供商名称，默认从配置读取
            model: 模型名称
            temperature: 温度参数，报告生成建议 0.3~0.5
            recursion_limit: 最大工具调用轮数
            name: Agent 名称
        """
        super().__init__(
            llm=llm,
            provider=provider,
            model=model,
            temperature=temperature,
            recursion_limit=recursion_limit,
            name=name,
            **kwargs,
        )
        self._system_prompt: str = REPORTER_SYSTEM_PROMPT

    # ── 子类需实现的属性 ──────────────────────────────────

    @property
    def system_prompt(self) -> str:
        return self._system_prompt

    @property
    def tools(self) -> list:
        return [
            query_opinions_by_timerange,
            query_alerts_by_timerange,
            save_report_to_db,
        ]

    # ── 配置方法 ──────────────────────────────────────────

    def set_system_prompt(self, prompt: str):
        """设置自定义系统提示词"""
        self._system_prompt = prompt
        self._built = False

    # ── 核心方法 ──────────────────────────────────────────

    def generate(
        self,
        type: str,
        time_start,
        time_end,
        opinions: Optional[List] = None,
    ) -> str:
        """
        生成舆情报告。

        参数:
            type: 报告类型 — "daily"（日报）/ "weekly"（周报）/ "adhoc"（专项）
            time_start: 覆盖时间范围起点，支持 datetime 或字符串 (如 "2026-07-15")
            time_end: 覆盖时间范围终点，支持 datetime 或字符串 (如 "2026-07-15")
            opinions: 舆情列表（OpinionCleaned 对象列表或 dict 列表）。
                      为 None 时自动从数据库按时间范围查询。

        返回:
            Markdown 格式的报告全文

        异常:
            ValueError: type 参数不合法
        """
        if type not in self.VALID_TYPES:
            raise ValueError(
                f"无效的报告类型: '{type}'，可选: {', '.join(self.VALID_TYPES)}"
            )

        # 自动将字符串转为 datetime，日期字符串自动补全时分秒
        time_start = self._ensure_datetime(time_start, is_start=True)
        time_end = self._ensure_datetime(time_end, is_start=False)

        self.logger.info(
            f"开始生成{type}报告: {time_start} ~ {time_end}"
            + (f", 外部传入 {len(opinions)} 条舆情" if opinions else "")
        )

        # 1. 获取舆情数据
        if opinions is None:
            opinions = self._fetch_opinions(time_start, time_end)
            self.logger.info(f"从 DB 查询到 {len(opinions)} 条舆情")
        else:
            self.logger.info(f"使用外部传入的 {len(opinions)} 条舆情")

        # 2. 获取预警数据
        alerts = self._fetch_alerts(time_start, time_end)
        self.logger.info(f"从 DB 查询到 {len(alerts)} 条预警")

        # 3. 组装 prompt
        prompt = build_report_prompt(
            report_type=type,
            time_start=time_start,
            time_end=time_end,
            opinions=opinions,
            alerts=alerts,
        )

        # 4. 调用 LLM 生成报告
        self.logger.info("调用 LLM 生成报告...")
        markdown_content = self.run(prompt)

        # 5. 写入数据库（如 LLM 已通过 save_report_to_db 存过，跳过）+ 保存到 outputs 目录
        title = self._make_title(type, time_start, time_end)
        if not self._report_exists_in_db(type, title):
            self._save_report(title, type, time_start, time_end, markdown_content)
        self._save_to_file(title, type, markdown_content)

        self.logger.info(f"报告生成完成: {title}, 长度={len(markdown_content)} 字符")
        return markdown_content

    # ── 内部方法 ──────────────────────────────────────────

    @staticmethod
    def _report_exists_in_db(report_type: str, title: str) -> bool:
        """查 DB 是否已有同类型+同标题的报告"""
        from db.database import SessionLocal
        from db.models import Report
        db = SessionLocal()
        try:
            return db.query(Report).filter(
                Report.type == report_type, Report.title == title
            ).count() > 0
        finally:
            db.close()

    @staticmethod
    def _ensure_datetime(value, is_start: bool = True) -> datetime:
        """
        将输入统一转为 datetime：
        - 已是 datetime → 直接返回
        - 字符串 "2026-07-15" → 转为 datetime(2026,7,15, 00:00:00) 或 (23:59:59)
        - 字符串 "2026-07-15T14:30:00" → 直接解析
        """
        if isinstance(value, datetime):
            return value

        if isinstance(value, str):
            # 1. 先尝试纯日期格式 "YYYY-MM-DD"（支持 start/end 补全）
            try:
                dt = datetime.strptime(value.strip(), "%Y-%m-%d")
                if not is_start:
                    dt = dt.replace(hour=23, minute=59, second=59)
                return dt
            except ValueError:
                pass

            # 2. 再尝试 ISO 格式 "YYYY-MM-DDTHH:MM:SS"
            try:
                return datetime.fromisoformat(value.strip())
            except ValueError:
                pass

        raise TypeError(
            f"time_start/time_end 应为 datetime 或字符串，收到: {type(value).__name__} = {value!r}"
        )

    def _fetch_opinions(self, time_start: datetime, time_end: datetime) -> list:
        """
        从数据库按文章发布时间查询已分析的舆情（优先 published_at，NULL 回退 collected_at）。
        返回 OpinionCleaned ORM 对象列表。
        """
        from db.database import SessionLocal
        from db.models import OpinionCleaned, OpinionRaw
        from sqlalchemy import func

        db = SessionLocal()
        try:
            # 按文章发布时间过滤：join raw 表，取 published_at NULL 时兜底 collected_at
            q = (
                db.query(OpinionCleaned)
                .join(OpinionRaw, OpinionCleaned.raw_id == OpinionRaw.id)
                .filter(
                    OpinionCleaned.sentiment_label.isnot(None),
                    func.coalesce(OpinionRaw.published_at, OpinionRaw.collected_at) >= time_start,
                    func.coalesce(OpinionRaw.published_at, OpinionRaw.collected_at) <= time_end,
                )
            )
            items = q.order_by(OpinionCleaned.id.desc()).all()
            return items
        finally:
            db.close()

    def _fetch_alerts(self, time_start: datetime, time_end: datetime) -> list:
        """
        从数据库按时间范围查询预警。
        返回 Alert ORM 对象列表。
        """
        from db.database import SessionLocal
        from db.models import Alert

        db = SessionLocal()
        try:
            q = db.query(Alert).filter(
                Alert.created_at >= time_start,
                Alert.created_at <= time_end,
            )
            return q.order_by(Alert.created_at.desc()).all()
        finally:
            db.close()

    @staticmethod
    def _make_title(
        report_type: str,
        time_start: datetime,
        time_end: datetime,
    ) -> str:
        """生成报告标题"""
        type_names = {"daily": "舆情日报", "weekly": "舆情周报", "monthly": "舆情月报", "adhoc": "舆情专项报告"}
        prefix = type_names.get(report_type, "舆情报告")

        if report_type == "daily":
            return f"{prefix} {time_start.strftime('%Y-%m-%d')}"
        elif report_type == "weekly":
            return f"{prefix} {time_start.strftime('%Y-%m-%d')} ~ {time_end.strftime('%Y-%m-%d')}"
        else:
            return f"{prefix} {time_start.strftime('%Y-%m-%d')}"

    def _save_report(
        self,
        title: str,
        report_type: str,
        time_start: datetime,
        time_end: datetime,
        content: str,
    ) -> Optional[int]:
        """
        将报告写入 reports 表。
        返回报告 ID，失败返回 None。
        """
        from db.database import SessionLocal
        from db.models import Report

        db = SessionLocal()
        try:
            report = Report(
                title=title,
                type=report_type,
                time_start=time_start,
                time_end=time_end,
                content=content,
                generated_at=datetime.now(),
            )
            db.add(report)
            db.commit()
            db.refresh(report)
            self.logger.info(f"报告已写入数据库: id={report.id}")
            return report.id
        except Exception as e:
            db.rollback()
            self.logger.error(f"写入报告失败: {e}")
            return None
        finally:
            db.close()

    def _save_to_file(
        self,
        title: str,
        report_type: str,
        content: str,
    ) -> Optional[Path]:
        """
        将报告保存到 outputs/ 目录。
        文件命名: outputs/{type}/舆情{type}_{timestamp}.md
        返回文件路径，失败返回 None。
        """
        try:
            from utils.config import get_settings

            output_dir = get_settings().output_dir
            # 按报告类型分子目录: outputs/daily/  outputs/weekly/  outputs/adhoc/
            type_dir = output_dir / report_type
            type_dir.mkdir(parents=True, exist_ok=True)

            # 文件名: 去除标题中的空格和特殊字符
            safe_title = title.replace(" ", "_").replace("~", "-").replace(":", "")
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{safe_title}_{timestamp}.md"
            filepath = type_dir / filename

            filepath.write_text(content, encoding="utf-8")
            self.logger.info(f"报告已保存到文件: {filepath}")
            return filepath
        except Exception as e:
            self.logger.error(f"保存报告文件失败: {e}")
            return None
