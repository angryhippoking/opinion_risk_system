# 🛰️ 舆情风险监测平台
第六组

基于 LangChain 的企业出海舆情风险监测与协同处置系统。LLM 驱动的智能采集 → 全维度分析 → 自动预警 → 报告生成，四阶段全自动流水线。

---

## 🏗️ 架构

```
┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐
│  Collector  │  │  Analyzer   │  │   Alerter   │  │  Reporter   │
│  智能采集    │→│  全维度分析  │→│  规则预警    │→│  报告生成    │
└─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘
       ↑               ↑               ↑               ↑
       └───────────────┴───────────────┴───────────────┘
                    共享 SQLite 数据库
                           ↓
              ┌─────────────────────┐
              │  FastAPI + WebSocket │
              │   REST API 服务      │
              └─────────────────────┘
```

## 📁 项目结构

```
opinion_risk_system/
├── agent/                  🤖 LangChain Agent 框架
│   ├── collector.py           智能采集 Agent（LLM 搜索策略）
│   ├── analyzer.py            全维度分析（情感/风险/实体/摘要）
│   ├── alerter.py             预警 Agent（红/橙/黄规则引擎）
│   ├── reporter.py            报告生成（日报/周报/月报/专项）
│   ├── base.py                Agent 基类
│   ├── llm.py                 LLM 工厂（DeepSeek/OpenAI/Ollama）
│   ├── factory.py             Agent 工厂（5 种类型）
│   ├── react.py / conversational.py / structured.py / rag.py
│   ├── prompts/               提示词模板库
│   ├── tools/                 15+ 内置工具
│   ├── memory/                对话记忆 / 向量记忆
│   ├── chains/                RAG 检索链 / 顺序链
│   └── examples/              10+ 可运行示例
│
├── api/                    🌐 FastAPI 服务
│   ├── app.py                 应用入口 + CORS
│   ├── websocket.py           WebSocket 实时推送
│   └── v1/                    dashboard / opinions / alerts / reports / sources
│
├── db/                     🗄️ 数据库层（SQLite）
│   ├── models.py              5 张表 ORM 模型
│   ├── crud.py                CRUD 操作封装
│   ├── database.py            连接管理
│   └── run_db_gui.py          数据库管理 GUI
│
├── spider/                 🕷️ 爬虫基础设施
│   ├── engines.py             FetchEngine（UA 轮换、延迟、重试、编码检测）
│   ├── parsers.py             正文提取 + 发布时间 + 语种检测(langdetect全语种)
│   ├── sources.py             信息源配置加载
│   ├── cleaner.py             清洗规则链（中英文去噪，语种不限）
│   ├── collector_config.json  采集配置（公司名等）
│   └── core/                  BaseSpider / DataCleaner（兼容层）
│
├── model/                  🧠 本地模型 & 知识库
│   ├── knowledge_base.py      ChromaDB 历史案例 RAG
│   ├── embeddings.py          Embedding 工厂（HuggingFace / 简单回退）
│   └── client.py              Ollama 客户端
│
├── data/                   📊 数据目录
│   ├── chroma/                知识库向量存储
│   ├── chroma_rag/            RAGAgent 文档向量库
│   ├── samples/               12 条历史样本案例
│   ├── sources.json           38 个舆情信息源配置
│   └── opinion_risk.db        SQLite 数据库
│
├── frontend/               🖥️ Web 前端（待开发）
├── utils/                  🔧 配置 / 日志 / 辅助工具
│
├── run_pipeline.py         🚀 4 线程并行流水线
├── run_pipeline_gui.py     🖥️ 流水线 GUI 面板
├── main.py                 🌐 API 服务入口
├── admin.py                🖥️ 统一后台管理面板
└── requirements.txt        📦 依赖清单
```

## 🚀 快速开始

### 1. 环境配置

```bash
# 创建虚拟环境
conda create -n opinion-risk python=3.11
conda activate opinion-risk

# 安装依赖
pip install -r requirements.txt

# 配置 .env（填入你的 API Key）
# 默认使用 DeepSeek，也可切换为 OpenAI / Ollama
DEEPSEEK_API_KEY=your-key-here
DEFAULT_PROVIDER=deepseek
```

### 2. 初始化数据库

```bash
python -c "from db.database import init_db; init_db()"
```

### 3. 启动

```bash
# 全自动流水线（采集→分析→预警→报告）
python run_pipeline.py

# 单次测试模式
python run_pipeline.py --once

# 历史采集（补采过去 7 天）
python run_pipeline.py --history

# 指定目标公司
python run_pipeline.py --company 比亚迪

# 启动 API 服务
python main.py --port 8000

# 后台管理 GUI
python admin.py
```

访问 `http://localhost:8000/docs` 查看 Swagger API 文档。

## 🤖 核心 Agent

| Agent | 功能 | 关键能力 |
|---|---|---|
| **CollectorAgent** | 智能采集 | LLM 搜索策略，DuckDuckGo+DuckDuckGo并发批量抓取，实时/历史双模式，严格时间窗校验，当日URL去重，循环续采至上限，海外舆情为主、语种不限、含社交平台 |
| **AnalyzerAgent** | 全维度分析 | 情感分析、风险分级(high/medium/low)、风险类型分类、实体提取、中文摘要、RAG 相似案例 |
| **AlertAgent** | 自动预警 | 8 条规则引擎 + LLM 增强，红🟥橙🟧黄🟨三级预警，数据库持久化 |
| **ReporterAgent** | 报告生成 | 日/周/月/专项 4 种类型，日末/周末/月末定时生成，按发布时间归数据，自动补报缺失，Markdown 输出 |

## 📊 数据库

SQLite 单文件零配置，5 张表：

| 表 | 说明 | 关键字段 |
|---|---|---|
| `opinions_raw` | 原始舆情 | source_name, url, title, content, lang, collected_at, published_at |
| `opinions_cleaned` | 清洗后 + 分析结果 | text, sentiment_label, risk_level, risk_type, entities, summary |
| `alerts` | 预警记录 | level(red/orange/yellow), rule, title, message, status |
| `reports` | 报告 | type(daily/weekly/monthly/adhoc), content(Markdown) |
| `sources_status` | 信息源状态 | name, status, articles_collected |

数据流：`opinions_raw → opinions_cleaned → (分析回填) → alerts + reports`

## 🌐 API 路由

| 方法 | 路由 | 说明 |
|---|---|---|
| GET | `/api/v1/dashboard/stats` | 仪表盘统计 |
| GET | `/api/v1/opinions` | 舆情列表（分页+筛选） |
| GET | `/api/v1/opinions/{id}` | 舆情详情 |
| GET | `/api/v1/alerts` | 预警列表 |
| POST | `/api/v1/alerts/{id}/resolve` | 处置预警 |
| GET | `/api/v1/reports` | 报告列表 |
| POST | `/api/v1/reports/generate` | 触发生成报告 |
| GET | `/api/v1/reports/{id}` | 报告详情 |
| GET | `/api/v1/sources` | 信息源状态 |
| WS | `/ws` | 实时推送 |

统一响应格式：`{"code": 0, "message": "ok", "data": {...}}`

## 🔧 LLM Provider

| Provider | 类型 | 默认模型 | 配置 |
|---|---|---|---|
| `deepseek` | API | `deepseek-chat` | `DEEPSEEK_API_KEY` |
| `openai` | API | `gpt-4o` | `OPENAI_API_KEY` |
| `ollama` | 本地 | `qwen2.5:7b` | 需本地 Ollama 服务运行 |

```bash
# .env 中切换
DEFAULT_PROVIDER=deepseek
```

## 🖥️ GUI 面板

| 命令 | 面板 | 功能 |
|---|---|---|
| `python admin.py` | 统一后台 | 流水线 + 数据库 + 智能体 一站式 |
| `python run_pipeline_gui.py` | 流水线面板 | 采集/分析/预警/报告 操作 |
| `python db/run_db_gui.py` | 数据库管理 | 数据查看、清理、导出 |
| `python agent/run_agent_gui.py` | 智能体管理 | 提示词编辑、知识库管理、Agent 测试 |

## 📖 子模块文档

| 模块 | 文档 |
|---|---|
| Agent | [agent/README.md](agent/README.md) |
| API | [api/README.md](api/README.md) |
| 数据库 | [db/README.md](db/README.md) |
| 数据 | [data/README.md](data/README.md) |
