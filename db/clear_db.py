"""
清空数据库 — 删除 opinions_raw / opinions_cleaned / alerts / reports / sources_status 全部数据
==========================================================================================
使用方式:
    python db/clear_db.py              # 交互确认后清空
    python db/clear_db.py --force      # 跳过确认直接清空
"""

import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db.database import SessionLocal, init_db
from db.models import OpinionRaw, OpinionCleaned, Alert, Report, SourceStatus

TABLES = [OpinionCleaned, Alert, Report, OpinionRaw, SourceStatus]  # 按外键顺序


def clear_all():
    """清空全部数据，返回每张表删除的行数"""
    db = SessionLocal()
    counts = {}
    try:
        for model in TABLES:
            n = db.query(model).delete()
            counts[model.__tablename__] = n
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    return counts


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="清空舆情数据库全部数据")
    parser.add_argument("--force", "-f", action="store_true", help="跳过确认直接清空")
    args = parser.parse_args()

    init_db()

    # 显示当前数据量
    db = SessionLocal()
    try:
        total = 0
        print("当前数据库状态:")
        for model in TABLES:
            n = db.query(model).count()
            total += n
            print(f"  {model.__tablename__:<22s}  {n} 行")
    finally:
        db.close()

    if total == 0:
        print("\n数据库已为空，无需清空。")
        sys.exit(0)

    # 确认
    if not args.force:
        print(f"\n⚠️  将删除以上 {total} 行数据，此操作不可逆！")
        resp = input("输入 y 确认清空: ").strip()
        if resp != "y":
            print("已取消。")
            sys.exit(0)

    # 执行
    print("\n清空中...")
    counts = clear_all()
    deleted = sum(counts.values())
    for tbl, n in counts.items():
        print(f"  {tbl:<22s}  删除 {n} 行")
    print(f"\n完成：共删除 {deleted} 行数据。")
