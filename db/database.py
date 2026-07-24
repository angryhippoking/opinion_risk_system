"""数据库连接 — SQLite 单文件，从 db/config.json 读取路径"""
import json
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = Path(__file__).resolve().parent / "config.json"


def get_db_path():
    """从配置文件读取数据库路径"""
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return ROOT / json.load(f)["db_path"]


engine = create_engine(f"sqlite:///{get_db_path()}", echo=False, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base = declarative_base()


def init_db():
    """创建所有表"""
    from db.models import OpinionRaw, OpinionCleaned, Alert, Report, SourceStatus  # noqa: F401
    Base.metadata.create_all(bind=engine)
    print(f"数据库已初始化: {get_db_path()}")


def get_db():
    """获取数据库会话（FastAPI 依赖注入用）"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
