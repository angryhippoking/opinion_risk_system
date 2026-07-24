# DB — 数据库模块

SQLite 单文件，零配置。数据库文件位于 `data/`，移植只需拷贝 `.db` 文件。

---

## 文件说明

| 文件 | 用途 |
|------|------|
| `config.json` | 数据库配置 — 指定当前操作哪个库 |
| `database.py` | 数据库连接 + `init_db()` 建表 |
| `models.py` | 5 张表的 SQLAlchemy 模型 |
| `crud.py` | 增删改查封装 |
| `view.py` | 命令行查看工具 |
| `view_tweets.py` | 查看 tweets 数据集 |
| `__init__.py` | 统一导出 |

---

## 配置文件 db/config.json

```json
{ "db_path": "data/opinion_risk.db" }
```

切库直接改路径：

```json
{ "db_path": "data/tweets.db" }
```

所有代码（`database.py`、`crud.py`、`view.py`）从此配置读取路径。

---

## 快速开始

```python
from db import init_db, OpinionRaw, OpinionCleaned, Alert, Report, SourceStatus
from db.crud import (
    insert_raw, insert_cleaned, mark_cleaned,
    get_opinions, update_analysis, get_unanalyzed,
    insert_alert, get_active_alerts, resolve_alert,
    insert_report, get_reports,
    update_source_status, get_sources_status,
)

# 初始化（首次使用）
init_db()
```

---

## CRUD 操作

### opinions_raw

```python
# 写入原始数据
raw = insert_raw(
    source_name="Reuters", source_category="overseas_primary",
    url="https://...", title="标题", content="正文...", lang="en",
)

# 获取未清洗记录
items = get_uncleaned_raws(limit=50)

# 标记已清洗
mark_cleaned(raw.id)
```

### opinions_cleaned

```python
# 写入清洗结果
cleaned = insert_cleaned(raw_id=raw.id, text="清洗后文本", lang="en", word_count=150)

# 分页查询（B 核心查询函数）
items, total = get_opinions(page=1, page_size=20, risk_level="high", lang="en", keyword="Brazil")

# 获取未分析记录（C 轮询）
items = get_unanalyzed(limit=50)

# 回填分析结果（C）
update_analysis(cleaned.id, sentiment_label="negative", sentiment_score=0.91,
                risk_level="high", risk_type="political",
                entities='[{"name":"巴西","type":"region"}]', summary="摘要")
```

### alerts

```python
# 创建预警（C）
alert = insert_alert(opinion_id=42, level="red", rule="high_risk",
                     title="红色预警", message="详情...")

# 查询活跃预警（B）
alerts = get_active_alerts(level="red")

# 处置预警（B）
resolve_alert(alert_id=3)
```

### reports（含去重保护：同 type+title 不重复插入）

```python
# 写入报告（B，自动去重）
report = insert_report(title="舆情日报 2026-07-14", type_="daily",
    time_start=datetime(2026,7,14), time_end=datetime(2026,7,15),
    content="# 日报\n## 概述\n...")

# 查询报告
reports = get_reports(type_="daily", limit=10)
```

### sources_status

```python
# 更新采集状态（D）
update_source_status(name="Reuters", category="overseas_primary",
    status="success", articles_collected=15, success=True)

# 查询所有状态（B）
sources = get_sources_status()
```

---

## 命令行查看

```bash
python db/view.py                        # 所有表内容 + 统计
python db/view.py -t opinions_raw        # 只看指定表
python db/view.py -n 20                  # 限制条数
python db/view.py --stats                # 只看统计
python db/view.py --schema               # 表结构
python db/view_tweets.py                 # 查看 tweets 数据集
```

---

## 完整工作流

```python
from db.crud import *
from datetime import datetime

# 采集 → 清洗 → 分析 → 预警 → 报告
raw = insert_raw("Reuters", "overseas_primary", "https://...", "标题", "正文", "en")
update_source_status("Reuters", "overseas_primary", "running")

cleaned = insert_cleaned(raw.id, "清洗后文本", "en", 120)
mark_cleaned(raw.id)
update_source_status("Reuters", "overseas_primary", "success", articles_collected=1, success=True)

update_analysis(cleaned.id, "negative", 0.91, "high", "political",
                '[{"name":"巴西","type":"region"}]', "摘要")
insert_alert(cleaned.id, "red", "high_risk", "政治风险预警", "详情")

items, total = get_opinions(page=1, page_size=20, risk_level="high")
alerts = get_active_alerts()
insert_report("日报", "daily", datetime(2026,7,14), datetime(2026,7,15), "# 日报\n...")
```

---

## 移植说明

1. 拷贝 `data/opinion_risk.db` 到目标机器
2. 依赖：`sqlalchemy` + `aiosqlite`
3. 无需安装 MySQL/PostgreSQL
4. 切换其他数据库只需改 `db/database.py` 的连接串
