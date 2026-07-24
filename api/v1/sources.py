"""
信息源管理路由 — GET /api/v1/sources
"""

from fastapi import APIRouter

from db.crud import get_sources_status

router = APIRouter()


@router.get("/sources")
def list_sources():
    """获取所有信息源采集状态"""
    sources = get_sources_status()

    return {
        "code": 0,
        "message": "ok",
        "data": {
            "items": [
                {
                    "id": s.id,
                    "name": s.name,
                    "category": s.category,
                    "last_crawl_at": s.last_crawl_at.isoformat() if s.last_crawl_at else None,
                    "last_success_at": s.last_success_at.isoformat() if s.last_success_at else None,
                    "articles_collected": s.articles_collected,
                    "status": s.status,
                    "error_log": s.error_log,
                }
                for s in sources
            ],
            "total": len(sources),
        },
    }
