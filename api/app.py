"""
FastAPI 应用实例 — 舆情风险监测平台
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.v1.router import router as v1_router
from api.websocket import router as ws_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期 — 启动/关闭时执行"""
    from utils.logger import get_logger
    logger = get_logger("API")
    logger.info("舆情风险监测平台 API 启动")
    yield
    logger.info("舆情风险监测平台 API 关闭")


app = FastAPI(
    title="舆情风险监测平台",
    description="企业出海舆情风险监测与协同处置 API",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — 允许前端开发服务器
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",   # Vite 默认端口
        "http://127.0.0.1:5173",
        "http://localhost:3000",   # 备用
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载路由
app.include_router(v1_router, prefix="/api/v1")
app.include_router(ws_router, prefix="/ws")


@app.get("/")
def root():
    """健康检查"""
    return {"code": 0, "message": "ok", "data": {"service": "舆情风险监测平台", "version": "1.0.0"}}
