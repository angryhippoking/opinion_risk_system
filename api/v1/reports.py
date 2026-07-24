"""
报告管理路由 — GET /api/v1/reports, POST /api/v1/reports/generate, GET /api/v1/reports/{id}
"""

from datetime import datetime

from fastapi import APIRouter, Query, HTTPException
from pydantic import BaseModel

from db.crud import insert_report, get_reports
from db.database import SessionLocal
from db.models import Report
from agent.reporter import ReporterAgent

router = APIRouter()


# ── 请求体模型 ──

class GenerateRequest(BaseModel):
    type: str = "daily"                              # daily / weekly / adhoc
    time_start: str = ""                             # ISO 或 YYYY-MM-DD
    time_end: str = ""                               # ISO 或 YYYY-MM-DD


@router.get("/reports")
def list_reports(
    type: str = Query(None, description="报告类型: daily/weekly/adhoc"),
    limit: int = Query(20, ge=1, le=100, description="返回条数"),
):
    """查询报告列表"""
    reports = get_reports(type_=type, limit=limit)

    return {
        "code": 0,
        "message": "ok",
        "data": {
            "items": [
                {
                    "id": r.id,
                    "title": r.title,
                    "type": r.type,
                    "time_start": r.time_start.isoformat() if r.time_start else None,
                    "time_end": r.time_end.isoformat() if r.time_end else None,
                    "content_preview": r.content[:300] if r.content else "",
                    "content_length": len(r.content) if r.content else 0,
                    "generated_at": r.generated_at.isoformat() if r.generated_at else None,
                }
                for r in reports
            ],
            "total": len(reports),
        },
    }


@router.post("/reports/generate")
def generate_report(req: GenerateRequest):
    """
    触发 ReporterAgent 生成舆情报告。

    请求体:
        {
          "type": "daily",
          "time_start": "2026-07-15",
          "time_end": "2026-07-15"
        }
    """
    from agent.reporter import ReporterAgent

    # 解析时间
    time_start = _parse_time(req.time_start, is_start=True)
    time_end = _parse_time(req.time_end, is_start=False)

    # 调 Agent 生成
    reporter = ReporterAgent()
    md_content = reporter.generate(req.type, time_start, time_end)

    # 报告已由 Agent 内部写入 DB + outputs/，这里查出来返回
    reports = get_reports(type_=req.type, limit=1)
    if reports:
        r = reports[0]
        return {
            "code": 0,
            "message": "ok",
            "data": {
                "id": r.id,
                "title": r.title,
                "type": r.type,
                "time_start": r.time_start.isoformat() if r.time_start else None,
                "time_end": r.time_end.isoformat() if r.time_end else None,
                "content": r.content,
                "generated_at": r.generated_at.isoformat() if r.generated_at else None,
            },
        }
    else:
        return {"code": 0, "message": "ok", "data": {"content": md_content}}


@router.get("/reports/{report_id}")
def get_report_detail(report_id: int):
    """获取报告全文"""
    db = SessionLocal()
    try:
        r = db.query(Report).filter(Report.id == report_id).first()
        if not r:
            raise HTTPException(status_code=404, detail="报告不存在")

        return {
            "code": 0,
            "message": "ok",
            "data": {
                "id": r.id,
                "title": r.title,
                "type": r.type,
                "time_start": r.time_start.isoformat() if r.time_start else None,
                "time_end": r.time_end.isoformat() if r.time_end else None,
                "content": r.content,
                "generated_at": r.generated_at.isoformat() if r.generated_at else None,
            },
        }
    finally:
        db.close()


# ── 辅助 ──

def _parse_time(value: str, is_start: bool = True) -> datetime:
    """解析时间字符串，支持 ISO 和 YYYY-MM-DD 格式"""
    if not value:
        now = datetime.now()
        return now.replace(hour=0, minute=0, second=0, microsecond=0) if is_start else now

    # 纯日期 "YYYY-MM-DD"
    try:
        dt = datetime.strptime(value.strip(), "%Y-%m-%d")
        if not is_start:
            dt = dt.replace(hour=23, minute=59, second=59)
        return dt
    except ValueError:
        pass

    # ISO 格式
    return datetime.fromisoformat(value.strip())
