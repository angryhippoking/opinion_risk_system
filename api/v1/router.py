"""
API v1 路由汇总
"""

from fastapi import APIRouter

from api.v1.dashboard import router as dashboard_router
from api.v1.opinions import router as opinions_router
from api.v1.alerts import router as alerts_router
from api.v1.reports import router as reports_router
from api.v1.sources import router as sources_router

router = APIRouter()

router.include_router(dashboard_router, tags=["仪表盘"])
router.include_router(opinions_router, tags=["舆情监测"])
router.include_router(alerts_router, tags=["预警中心"])
router.include_router(reports_router, tags=["报告管理"])
router.include_router(sources_router, tags=["信息源"])
