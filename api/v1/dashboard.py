"""
仪表盘路由 — GET /api/v1/dashboard/stats
"""

from datetime import datetime, timedelta

from fastapi import APIRouter
from sqlalchemy import func

from db.database import SessionLocal
from db.models import OpinionCleaned, OpinionRaw, Alert, SourceStatus

router = APIRouter()

# 辅助：按发布时间（NULL 回退 collected_at）过滤
def _published_filter(q, start_dt=None, end_dt=None):
    q = q.join(OpinionRaw, OpinionCleaned.raw_id == OpinionRaw.id)
    pub = func.coalesce(OpinionRaw.published_at, OpinionRaw.collected_at)
    if start_dt is not None:
        q = q.filter(pub >= start_dt)
    if end_dt is not None:
        q = q.filter(pub <= end_dt)
    return q

router = APIRouter()


@router.get("/dashboard/stats")
def get_stats():
    """获取仪表盘统计数据"""
    db = SessionLocal()
    try:
        # ── 舆情总数 ──
        total_opinions = db.query(func.count(OpinionCleaned.id)).scalar() or 0

        # ── 今日新增（按发布时间，NULL 回退采集时间）──
        today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        today_new = _published_filter(
            db.query(func.count(OpinionCleaned.id)), start_dt=today_start
        ).scalar() or 0

        # ── 待分析数 ──
        unanalyzed = db.query(func.count(OpinionCleaned.id)).filter(
            OpinionCleaned.sentiment_label.is_(None)
        ).scalar() or 0

        # ── 风险分布 ──
        high = db.query(func.count(OpinionCleaned.id)).filter(
            OpinionCleaned.risk_level == "high"
        ).scalar() or 0
        medium = db.query(func.count(OpinionCleaned.id)).filter(
            OpinionCleaned.risk_level == "medium"
        ).scalar() or 0
        low = db.query(func.count(OpinionCleaned.id)).filter(
            OpinionCleaned.risk_level == "low"
        ).scalar() or 0

        # ── 情感分布 ──
        pos = db.query(func.count(OpinionCleaned.id)).filter(
            OpinionCleaned.sentiment_label == "positive"
        ).scalar() or 0
        neg = db.query(func.count(OpinionCleaned.id)).filter(
            OpinionCleaned.sentiment_label == "negative"
        ).scalar() or 0
        neu = db.query(func.count(OpinionCleaned.id)).filter(
            OpinionCleaned.sentiment_label == "neutral"
        ).scalar() or 0

        # ── 活跃预警 ──
        active_alerts = db.query(func.count(Alert.id)).filter(
            Alert.status == "active"
        ).scalar() or 0

        red_alerts = db.query(func.count(Alert.id)).filter(
            Alert.status == "active", Alert.level == "red"
        ).scalar() or 0

        # ── 近 7 天情感趋势（按发布时间，NULL 回退采集时间）──
        sentiment_trend = []
        for i in range(6, -1, -1):
            day = datetime.now().date() - timedelta(days=i)
            day_start = datetime.combine(day, datetime.min.time())
            day_end = datetime.combine(day, datetime.max.time())

            day_pos = _published_filter(
                db.query(func.count(OpinionCleaned.id)),
                start_dt=day_start, end_dt=day_end
            ).filter(OpinionCleaned.sentiment_label == "positive").scalar() or 0
            day_neg = _published_filter(
                db.query(func.count(OpinionCleaned.id)),
                start_dt=day_start, end_dt=day_end
            ).filter(OpinionCleaned.sentiment_label == "negative").scalar() or 0
            day_neu = _published_filter(
                db.query(func.count(OpinionCleaned.id)),
                start_dt=day_start, end_dt=day_end
            ).filter(OpinionCleaned.sentiment_label == "neutral").scalar() or 0

            sentiment_trend.append({
                "date": str(day),
                "positive": day_pos,
                "negative": day_neg,
                "neutral": day_neu,
            })

        # ── 信息源状态 ──
        sources = db.query(SourceStatus).all()
        src_total = len(sources)
        src_running = sum(1 for s in sources if s.status == "running")
        src_success = sum(1 for s in sources if s.status == "success")
        src_error = sum(1 for s in sources if s.status == "error")
        src_pending = sum(1 for s in sources if s.status == "pending")

        return {
            "code": 0,
            "message": "ok",
            "data": {
                "total_opinions": total_opinions,
                "today_new": today_new,
                "unanalyzed": unanalyzed,
                "risk_distribution": {"high": high, "medium": medium, "low": low},
                "sentiment_distribution": {"positive": pos, "negative": neg, "neutral": neu},
                "active_alerts": active_alerts,
                "red_alerts": red_alerts,
                "sentiment_trend": sentiment_trend,
                "sources_status": {
                    "total": src_total,
                    "running": src_running,
                    "success": src_success,
                    "error": src_error,
                    "pending": src_pending,
                },
            },
        }
    finally:
        db.close()
