"""
ReporterAgent 专用工具 — 舆情数据查询 / 预警查询 / 报告存储
"""

from datetime import datetime
from typing import Optional

from langchain_core.tools import tool

from db.database import SessionLocal
from db.models import OpinionCleaned, OpinionRaw, Alert, Report
from sqlalchemy import func
from utils.logger import get_logger

logger = get_logger("ReporterTools")


@tool
def query_opinions_by_timerange(
    time_start: str,
    time_end: str,
    risk_level: Optional[str] = None,
    sentiment_label: Optional[str] = None,
    limit: int = 500,
) -> str:
    """
    按时间范围查询已分析的舆情数据。返回 JSON 格式的舆情列表。

    参数:
        time_start: 起始时间，ISO 格式字符串，如 "2026-07-14T00:00:00"
        time_end: 结束时间，ISO 格式字符串，如 "2026-07-15T00:00:00"
        risk_level: 可选，按风险等级筛选（high / medium / low）
        sentiment_label: 可选，按情感标签筛选（positive / negative / neutral）
        limit: 最大返回条数，默认 500

    返回:
        JSON 字符串，包含舆情列表和总数
    """
    import json

    db = SessionLocal()
    try:
        start_dt = datetime.fromisoformat(time_start)
        end_dt = datetime.fromisoformat(time_end)

        # 按文章发布时间过滤：join raw 表，published_at NULL 回退 collected_at
        q = (
            db.query(OpinionCleaned)
            .join(OpinionRaw, OpinionCleaned.raw_id == OpinionRaw.id)
            .filter(
                OpinionCleaned.sentiment_label.isnot(None),
                func.coalesce(OpinionRaw.published_at, OpinionRaw.collected_at) >= start_dt,
                func.coalesce(OpinionRaw.published_at, OpinionRaw.collected_at) <= end_dt,
            )
        )

        if risk_level:
            q = q.filter(OpinionCleaned.risk_level == risk_level)
        if sentiment_label:
            q = q.filter(OpinionCleaned.sentiment_label == sentiment_label)

        total = q.count()
        items = q.order_by(OpinionCleaned.id.desc()).limit(limit).all()

        result = []
        for op in items:
            result.append({
                "id": op.id,
                "raw_id": op.raw_id,
                "text": op.text[:500] if op.text else "",  # 截断长文本
                "lang": op.lang,
                "word_count": op.word_count,
                "sentiment_label": op.sentiment_label,
                "sentiment_score": op.sentiment_score,
                "risk_level": op.risk_level,
                "risk_type": op.risk_type,
                "entities": op.entities,
                "summary": op.summary,
                "analyzed_at": op.analyzed_at.isoformat() if op.analyzed_at else None,
                "cleaned_at": op.cleaned_at.isoformat() if op.cleaned_at else None,
            })

        logger.info(f"查询舆情: time={time_start}~{time_end}, total={total}, returned={len(result)}")
        return json.dumps({"total": total, "items": result}, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"查询舆情失败: {e}")
        return json.dumps({"error": str(e), "total": 0, "items": []})
    finally:
        db.close()


@tool
def query_alerts_by_timerange(
    time_start: str,
    time_end: str,
    level: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 200,
) -> str:
    """
    按时间范围查询预警数据。返回 JSON 格式的预警列表。

    参数:
        time_start: 起始时间，ISO 格式字符串，如 "2026-07-14T00:00:00"
        time_end: 结束时间，ISO 格式字符串，如 "2026-07-15T00:00:00"
        level: 可选，按预警级别筛选（red / orange / yellow）
        status: 可选，按状态筛选（active / resolved / dismissed），默认查全部
        limit: 最大返回条数，默认 200

    返回:
        JSON 字符串，包含预警列表和总数
    """
    import json

    db = SessionLocal()
    try:
        start_dt = datetime.fromisoformat(time_start)
        end_dt = datetime.fromisoformat(time_end)

        q = db.query(Alert).filter(
            Alert.created_at >= start_dt,
            Alert.created_at <= end_dt,
        )

        if level:
            q = q.filter(Alert.level == level)
        if status:
            q = q.filter(Alert.status == status)

        total = q.count()
        items = q.order_by(Alert.created_at.desc()).limit(limit).all()

        result = []
        for a in items:
            result.append({
                "id": a.id,
                "opinion_id": a.opinion_id,
                "level": a.level,
                "rule": a.rule,
                "title": a.title,
                "message": a.message,
                "status": a.status,
                "created_at": a.created_at.isoformat() if a.created_at else None,
                "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
            })

        logger.info(f"查询预警: time={time_start}~{time_end}, total={total}, returned={len(result)}")
        return json.dumps({"total": total, "items": result}, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"查询预警失败: {e}")
        return json.dumps({"error": str(e), "total": 0, "items": []})
    finally:
        db.close()


@tool
def save_report_to_db(
    title: str,
    type_: str,
    time_start: str,
    time_end: str,
    content: str,
) -> str:
    """
    将生成的报告保存到数据库 reports 表。

    参数:
        title: 报告标题，如 "舆情日报 2026-07-15"
        type_: 报告类型（daily / weekly / adhoc）
        time_start: 覆盖时间起点，ISO 格式字符串
        time_end: 覆盖时间终点，ISO 格式字符串
        content: 报告正文（Markdown 格式）

    返回:
        JSON 字符串，包含生成的报告 ID
    """
    import json

    db = SessionLocal()
    try:
        start_dt = datetime.fromisoformat(time_start)
        end_dt = datetime.fromisoformat(time_end)

        # 去重：同类型+同标题已存在则返回已有记录，不重复插入
        existing = db.query(Report).filter(
            Report.type == type_, Report.title == title
        ).first()
        if existing:
            logger.info(f"报告已存在，跳过: id={existing.id}, title={title}")
            return json.dumps({
                "success": True, "report_id": existing.id,
                "title": title, "dedup": True,
                "generated_at": existing.generated_at.isoformat(),
            }, ensure_ascii=False)

        report = Report(
            title=title,
            type=type_,
            time_start=start_dt,
            time_end=end_dt,
            content=content,
            generated_at=datetime.now(),
        )
        db.add(report)
        db.commit()
        db.refresh(report)

        logger.info(f"报告已保存: id={report.id}, title={title}, type={type_}")
        return json.dumps({
            "success": True,
            "report_id": report.id,
            "title": title,
            "generated_at": report.generated_at.isoformat(),
        }, ensure_ascii=False)
    except Exception as e:
        db.rollback()
        logger.error(f"保存报告失败: {e}")
        return json.dumps({"error": str(e), "success": False})
    finally:
        db.close()
