"""
FastAPI 依赖注入
"""

from db.database import SessionLocal


def get_db():
    """获取数据库会话，请求结束时自动关闭"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
