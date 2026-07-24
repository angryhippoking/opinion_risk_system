# Data — 数据目录

---

## 结构

```
data/
├── sources.json           # 舆情信息源配置（38 个爬取目标）
├── samples/               # 样本数据（历史案例等）
├── chroma/                # 向量存储（RAG 知识库）
├── raw/                   # 爬虫原始数据缓存
└── processed/             # 清洗后中间文件
```

---

## 数据库

项目使用 SQLite 单文件数据库，零配置。数据库文件位于 `data/` 目录。

使用 `db/config.json` 指定当前操作的数据库路径：

```json
{ "db_path": "data/opinion_risk.db" }
```

### 查看数据

```bash
python db/view.py                    # 所有表内容 + 统计
python db/view.py -t opinions_raw    # 只看指定表
python db/view.py --schema           # 查看表结构
python db/view.py --stats            # 情感/风险/语种分布
```

---

## 表结构

### opinions_raw — 原始舆情

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | INTEGER PK | 自增主键 |
| `source_name` | VARCHAR(200) | 来源名称 |
| `source_category` | VARCHAR(50) | 来源类别 |
| `url` | VARCHAR(2048) | 原文链接 |
| `title` | VARCHAR(1000) | 标题 |
| `content` | TEXT | 正文全文 |
| `lang` | VARCHAR(10) | 语种代码 |
| `raw_html` | TEXT | 原始 HTML（可选） |
| `collected_at` | DATETIME | 系统采集时间 |
| `published_at` | DATETIME | 页面实际发布时间（从网页提取，可为空；报告按此字段归入日/周/月） |
| `cleaned` | BOOLEAN | 是否已清洗 |

### opinions_cleaned — 清洗后舆情 + 分析结果

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | INTEGER PK | 自增主键 |
| `raw_id` | FK | 关联 opinions_raw.id |
| `text` | TEXT | 清洗后纯文本 |
| `lang` | VARCHAR(10) | 语种代码 |
| `word_count` | INTEGER | 词数 |
| `cleaned_at` | DATETIME | 清洗时间 |
| `sentiment_label` | VARCHAR(10) | positive / negative / neutral |
| `sentiment_score` | FLOAT | 置信度 0.0~1.0 |
| `risk_level` | VARCHAR(10) | high / medium / low |
| `risk_type` | VARCHAR(30) | political / labor / environmental / quality / other |
| `entities` | TEXT | JSON: `[{"name":"xx","type":"brand"}]` |
| `summary` | TEXT | 一句话摘要 |
| `analyzed_at` | DATETIME | 分析完成时间 |

### alerts — 预警记录

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | INTEGER PK | 自增主键 |
| `opinion_id` | FK | 关联 opinions_cleaned.id |
| `level` | VARCHAR(10) | red / orange / yellow / none（无预警） |
| `rule` | VARCHAR(100) | 触发规则 |
| `title` | VARCHAR(500) | 预警标题 |
| `message` | TEXT | 预警详情 |
| `status` | VARCHAR(20) | active / resolved / skipped |
| `created_at` | DATETIME | 创建时间 |
| `resolved_at` | DATETIME | 处置时间 |

### reports — 报告

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | INTEGER PK | 自增主键 |
| `title` | VARCHAR(500) | 报告标题 |
| `type` | VARCHAR(20) | daily / weekly / monthly / adhoc |
| `time_start` | DATETIME | 覆盖时间起点 |
| `time_end` | DATETIME | 覆盖时间终点 |
| `content` | TEXT | 报告正文（Markdown） |
| `generated_at` | DATETIME | 生成时间 |

### sources_status — 信息源采集状态

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | INTEGER PK | 自增主键 |
| `name` | VARCHAR(200) UNIQUE | 来源名称 |
| `category` | VARCHAR(50) | 来源类别 |
| `last_crawl_at` | DATETIME | 最近采集时间 |
| `last_success_at` | DATETIME | 最近成功时间 |
| `articles_collected` | INTEGER | 累计采集数 |
| `status` | VARCHAR(20) | pending / running / success / error |
| `error_log` | TEXT | 最近错误信息 |

---

## 数据流

```
CollectorAgent (LLM搜索+批量抓取) → opinions_raw (原始+published_at)
     → Cleaner (清洗，语种不限，≥5字) → opinions_cleaned (纯文本)
     → AnalyzerAgent (分析) → 回填 sentiment / risk / entities / summary
     → AlertAgent (预警) → alerts
     → ReporterAgent (报告，按published_at归入日/周/月) → reports
     → API (查询) → Frontend (展示)
```

---

## 信息源配置 sources.json

4 大类 38 个舆情信息源：

| 大类 | 数量 | 包含 |
|------|------|------|
| `official_domestic` | 6 | 海外网舆情中心、新华丝路、一带一路网、商务部等 |
| `overseas_primary` | 19 | Reuters/AP/BBC/NYT 通讯社、X/Facebook/Reddit 社交、Amnesty/Greenpeace NGO |
| `commercial_platforms` | 8 | Brandwatch、Talkwalker、沃观、智慧星光等 |
| `international_thinktanks` | 5 | Brookings、Carnegie、Pew Research、ORF、CSIS |

每个源包含 `name`、`url`、`rss`、`frequency`、`priority` 等字段。
