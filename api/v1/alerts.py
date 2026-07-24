"""
预警中心路由 — GET /api/v1/alerts, POST /api/v1/alerts/{id}/resolve
"""

from fastapi import APIRouter, Query, HTTPException

from db.crud import get_active_alerts, resolve_alert
from db.database import SessionLocal
from db.models import Alert

router = APIRouter()


@router.get("/alerts")
def list_alerts(
    level: str = Query(None, description="预警级别: red/orange/yellow"),
    status: str = Query("active", description="状态: active/resolved/dismissed"),
    limit: int = Query(100, ge=1, le=500, description="返回条数上限"),
):
    """查询预警列表"""
    db = SessionLocal()
    try:
        q = db.query(Alert)

        if level:
            q = q.filter(Alert.level == level)
        if status:
            q = q.filter(Alert.status == status)

        total = q.count()
        items = q.order_by(Alert.created_at.desc()).limit(limit).all()

        return {
            "code": 0,
            "message": "ok",
            "data": {
                "items": [
                    {
                        "id": a.id,
                        "opinion_id": a.opinion_id,
                        "level": a.level,
                        "rule": a.rule,
                        "title": a.title,
                        "message": a.message,
                        "status": a.status,
                        "created_at": a.created_at.isoformat() if a.created_at else None,
                        "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
                    }
                    for a in items
                ],
                "total": total,
            },
        }
    finally:
        db.close()


@router.post("/alerts/{alert_id}/resolve")
def resolve(alert_id: int):
    """处置预警 — 标记为已解决"""
    db = SessionLocal()
    try:
        alert = db.query(Alert).filter(Alert.id == alert_id).first()
        if not alert:
            raise HTTPException(status_code=404, detail="预警记录不存在")

        from datetime import datetime
        alert.status = "resolved"
        alert.resolved_at = datetime.now()
        db.commit()

        return {"code": 0, "message": "ok", "data": {"id": alert_id, "status": "resolved"}}
    finally:
        db.close()
