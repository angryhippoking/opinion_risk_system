"""
舆情监测路由 — GET /api/v1/opinions, GET /api/v1/opinions/{id}
"""

import json

from fastapi import APIRouter, Query, HTTPException
from sqlalchemy.orm import joinedload

from db.crud import get_opinions
from db.database import SessionLocal
from db.models import OpinionCleaned, OpinionRaw, Alert

router = APIRouter()


def _serialize_opinion(op: OpinionCleaned) -> dict:
    """将 ORM 对象序列化为 JSON 安全的 dict"""
    entities = None
    if op.entities:
        try:
            entities = json.loads(op.entities) if isinstance(op.entities, str) else op.entities
        except json.JSONDecodeError:
            entities = op.entities

    return {
        "id": op.id,
        "raw_id": op.raw_id,
        "text": op.text[:500] if op.text else "",      # 列表页截断
        "full_text": op.text,                            # 详情页可用
        "lang": op.lang,
        "word_count": op.word_count,
        "sentiment_label": op.sentiment_label,
        "sentiment_score": op.sentiment_score,
        "risk_level": op.risk_level,
        "risk_type": op.risk_type,
        "entities": entities,
        "summary": op.summary,
        "cleaned_at": op.cleaned_at.isoformat() if op.cleaned_at else None,
        "analyzed_at": op.analyzed_at.isoformat() if op.analyzed_at else None,
    }


@router.get("/opinions")
def list_opinions(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=200, description="每页条数"),
    risk_level: str = Query(None, description="风险等级: high/medium/low"),
    sentiment_label: str = Query(None, description="情感: positive/negative/neutral"),
    lang: str = Query(None, description="语种"),
    source_name: str = Query(None, description="来源名称"),
    keyword: str = Query(None, description="全文搜索关键词"),
):
    """分页查询舆情列表，支持多条件筛选"""
    items, total = get_opinions(
        page=page,
        page_size=page_size,
        risk_level=risk_level,
        lang=lang,
        source_name=source_name,
        keyword=keyword,
    )

    # 如果指定了 sentiment_label，在内存中过滤（crud 暂不支持）
    if sentiment_label:
        items = [op for op in items if op.sentiment_label == sentiment_label]
        total = len(items)

    return {
        "code": 0,
        "message": "ok",
        "data": {
            "items": [_serialize_opinion(op) for op in items],
            "total": total,
            "page": page,
            "page_size": page_size,
        },
    }


@router.get("/opinions/{opinion_id}")
def get_opinion_detail(opinion_id: int):
    """获取舆情详情，含原始记录和关联预警"""
    db = SessionLocal()
    try:
        op = db.query(OpinionCleaned).filter(OpinionCleaned.id == opinion_id).first()
        if not op:
            raise HTTPException(status_code=404, detail="舆情记录不存在")

        # 查关联原始记录
        raw = db.query(OpinionRaw).filter(OpinionRaw.id == op.raw_id).first()

        # 查关联预警
        alerts = db.query(Alert).filter(Alert.opinion_id == opinion_id).all()

        detail = _serialize_opinion(op)

        if raw:
            detail["source"] = {
                "name": raw.source_name,
                "category": raw.source_category,
                "url": raw.url,
                "title": raw.title,
                "published_at": raw.published_at.isoformat() if raw.published_at
                                else (raw.collected_at.isoformat() if raw.collected_at else None),
            }

        detail["alerts"] = [
            {
                "id": a.id,
                "level": a.level,
                "rule": a.rule,
                "title": a.title,
                "message": a.message,
                "status": a.status,
                "created_at": a.created_at.isoformat() if a.created_at else None,
                "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
            }
            for a in alerts
        ]

        return {"code": 0, "message": "ok", "data": detail}
    finally:
        db.close()
