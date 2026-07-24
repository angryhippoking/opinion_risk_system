"""直接运行查看 tweets.db 全部数据"""
import sys, os
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from db.database import Base
from db.models import OpinionRaw, OpinionCleaned, Alert, Report, SourceStatus
from db.view import show_summary, show_stats, show_table

db_path = os.path.join(os.path.dirname(__file__), "..", "data", "tweets.db")
engine = create_engine(f"sqlite:///{db_path}", echo=False, connect_args={"check_same_thread": False})
db = sessionmaker(bind=engine)()

show_summary(db)
show_stats(db)

for name, model in [
    ("opinions_raw", OpinionRaw), ("opinions_cleaned", OpinionCleaned),
    ("alerts", Alert), ("reports", Report), ("sources_status", SourceStatus),
]:
    rows = db.query(model).order_by(model.id.desc()).limit(5).all()
    if rows:
        show_table(db, model, 5)

db.close()
input("\n按 Enter 退出...")
