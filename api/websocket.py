"""
WebSocket 实时推送 — /ws

三种推送消息类型:
  - alert:           新预警（C 写入 alerts 表时触发）
  - opinion_update:  舆情更新（D 写入新数据时触发）
  - source_status:   采集状态变更（D 更新 sources_status 时触发）
"""

import json
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from utils.logger import get_logger

logger = get_logger("WebSocket")

router = APIRouter()

# 连接池
_connections: list[WebSocket] = []


@router.websocket("")
async def ws_endpoint(websocket: WebSocket):
    """WebSocket 连接端点"""
    await websocket.accept()
    _connections.append(websocket)
    logger.info(f"WebSocket 连接建立，当前连接数: {len(_connections)}")

    try:
        # 发送欢迎消息
        await websocket.send_json({
            "type": "connected",
            "data": {"message": "已连接到舆情风险监测平台", "connections": len(_connections)},
        })

        # 保持连接，接收客户端心跳
        while True:
            data = await websocket.receive_text()
            # 处理心跳
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        logger.info("WebSocket 客户端主动断开")
    except Exception as e:
        logger.warning(f"WebSocket 异常: {e}")
    finally:
        if websocket in _connections:
            _connections.remove(websocket)
        logger.info(f"WebSocket 连接断开，当前连接数: {len(_connections)}")


async def broadcast(msg: dict):
    """
    向所有已连接的 WebSocket 客户端广播消息。
    其他模块（C/D 的分析/预警/爬虫）可调用此函数推送实时消息。

    使用方式:
        from api.websocket import broadcast
        import asyncio

        asyncio.create_task(broadcast({
            "type": "alert",
            "data": {"id": 42, "level": "red", "title": "..."},
        }))
    """
    disconnected = []
    for ws in _connections:
        try:
            await ws.send_json(msg)
        except Exception:
            disconnected.append(ws)

    # 清理断开的连接
    for ws in disconnected:
        if ws in _connections:
            _connections.remove(ws)


def broadcast_sync(msg: dict):
    """
    同步版本的广播（供同步代码调用）。

    使用方式:
        from api.websocket import broadcast_sync
        broadcast_sync({"type": "alert", "data": {...}})
    """
    import asyncio

    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            loop.create_task(broadcast(msg))
        else:
            loop.run_until_complete(broadcast(msg))
    except RuntimeError:
        # 没有事件循环，创建新的
        loop = asyncio.new_event_loop()
        loop.run_until_complete(broadcast(msg))
        loop.close()
