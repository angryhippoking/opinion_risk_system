"""
查看数据库表内容 — 示例脚本
======================

用法:
  python db/view.py                      # 查看所有表摘要
  python db/view.py -t opinions_raw       # 查看指定表数据
  python db/view.py -t alerts -n 20       # 查看最近20条
  python db/view.py -t opinions_cleaned --stats  # 统计情感/风险分布
  python db/view.py --schema             # 查看表结构
"""

import sys
import os
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
# 确保项目根目录在 sys.path 中
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import func
from db.database import SessionLocal
from db.models import OpinionRaw, OpinionCleaned, Alert, Report, SourceStatus


def show_schema():
    """打印 5 张表的结构"""
    schemas = {
        "opinions_raw": [
            "id INTEGER PK", "source_name VARCHAR(200) NN", "source_category VARCHAR(50) NN",
            "url VARCHAR(2048) NN", "title VARCHAR(1000) NN", "content TEXT NN",
            "lang VARCHAR(10) NN", "raw_html TEXT", "collected_at DATETIME NN", "published_at DATETIME", "cleaned BOOLEAN NN",
        ],
        "opinions_cleaned": [
            "id INTEGER PK", "raw_id INTEGER FK NN", "text TEXT NN", "lang VARCHAR(10) NN",
            "word_count INTEGER NN", "cleaned_at DATETIME NN",
            "sentiment_label VARCHAR(10)", "sentiment_score FLOAT",
            "risk_level VARCHAR(10)", "risk_type VARCHAR(30)",
            "entities TEXT(JSON)", "summary TEXT", "analyzed_at DATETIME",
        ],
        "alerts": [
            "id INTEGER PK", "opinion_id INTEGER FK NN", "level VARCHAR(10) NN",
            "rule VARCHAR(100) NN", "title VARCHAR(500) NN", "message TEXT NN",
            "status VARCHAR(20) NN default='active'", "created_at DATETIME NN", "resolved_at DATETIME",
        ],
        "reports": [
            "id INTEGER PK", "title VARCHAR(500) NN", "type VARCHAR(20) NN",
            "time_start DATETIME NN", "time_end DATETIME NN",
            "content TEXT(Markdown) NN", "generated_at DATETIME NN",
        ],
        "sources_status": [
            "id INTEGER PK", "name VARCHAR(200) UNIQUE NN", "category VARCHAR(50) NN",
            "last_crawl_at DATETIME", "last_success_at DATETIME",
            "articles_collected INTEGER NN", "status VARCHAR(20) NN", "error_log TEXT",
        ],
    }
    for table, cols in schemas.items():
        print(f"\n{'='*60}")
        print(f"  {table}")
        print(f"{'='*60}")
        for c in cols:
            print(f"    {c}")


def show_summary(db):
    """所有表行数概览"""
    tables = [
        ("opinions_raw", OpinionRaw),
        ("opinions_cleaned", OpinionCleaned),
        ("alerts", Alert),
        ("reports", Report),
        ("sources_status", SourceStatus),
    ]
    print(f"\n{'Table':<25} {'Rows':>6}")
    print("-" * 33)
    for name, model in tables:
        count = db.query(func.count(model.id)).scalar()
        print(f"{name:<25} {count:>6}")


def _format_table(cols, rows, max_width=40):
    """将列名+行数据格式化为对齐表格"""
    # 计算每列宽度
    widths = []
    for i, col in enumerate(cols):
        w = len(str(col))
        for row in rows:
            val = str(row[i]) if row[i] is not None else ""
            w = max(w, min(len(val), max_width))
        widths.append(w)

    # 分隔线
    sep = "+" + "+".join("-" * (w + 2) for w in widths) + "+"

    def fmt_row(vals):
        parts = []
        for i, v in enumerate(vals):
            s = str(v) if v is not None else ""
            if len(s) > max_width:
                s = s[:max_width - 3] + "..."
            parts.append(f" {s:<{widths[i]}} ")
        return "|" + "|".join(parts) + "|"

    lines = [sep, fmt_row(cols), sep]
    for row in rows:
        lines.append(fmt_row(row))
    lines.append(sep)
    return "\n".join(lines)


def show_table(db, model, limit=10):
    """列出表内容（表格格式）"""
    cols = [c.name for c in model.__table__.columns]
    rows = db.query(model).order_by(model.id.desc()).limit(limit).all()
    if not rows:
        print("(空)")
        return

    data = [[getattr(r, c) for c in cols] for r in rows]
    print(_format_table(cols, data))


def show_stats(db):
    """opinions_cleaned 统计"""
    # 情感分布
    print("\n--- sentiment_label 分布 ---")
    rows = db.query(OpinionCleaned.sentiment_label, func.count()).group_by(
        OpinionCleaned.sentiment_label).all()
    for label, cnt in rows:
        print(f"  {label or '(未分析)'}: {cnt}")

    # 风险分布
    print("\n--- risk_level 分布 ---")
    rows = db.query(OpinionCleaned.risk_level, func.count()).group_by(
        OpinionCleaned.risk_level).all()
    for level, cnt in rows:
        print(f"  {level or '(未评估)'}: {cnt}")

    # 语种分布
    print("\n--- lang 分布 ---")
    rows = db.query(OpinionCleaned.lang, func.count()).group_by(
        OpinionCleaned.lang).order_by(func.count().desc()).limit(10).all()
    for lang, cnt in rows:
        print(f"  {lang}: {cnt}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="查看数据库表内容")
    parser.add_argument("-t", "--table", type=str, help="表名: opinions_raw / opinions_cleaned / alerts / reports / sources_status")
    parser.add_argument("-n", "--limit", type=int, default=10, help="显示行数 (默认10)")
    parser.add_argument("--stats", action="store_true", help="opinions_cleaned 统计")
    parser.add_argument("--schema", action="store_true", help="查看表结构")
    args = parser.parse_args()

    db = SessionLocal()

    try:
        model_map = {
            "opinions_raw": OpinionRaw, "opinions_cleaned": OpinionCleaned,
            "alerts": Alert, "reports": Report, "sources_status": SourceStatus,
        }

        if args.schema:
            show_schema()
        elif args.table:
            model = model_map.get(args.table)
            if model is None:
                print(f"未知表: {args.table}，可选: {list(model_map.keys())}")
            elif args.stats and args.table == "opinions_cleaned":
                show_stats(db)
            else:
                show_table(db, model, args.limit)
        elif args.stats:
            show_stats(db)
        else:
            show_summary(db)
            show_stats(db)
            for name, model in model_map.items():
                rows = db.query(model).order_by(model.id.desc()).limit(args.limit).all()
                if rows:
                    show_table(db, model, args.limit)
    finally:
        db.close()
