# Agent 模块 — 舆情风险系统的智能体引擎

基于 LangChain 的多功能 Agent 开发框架，负责所有 LLM 推理、工具调用和 Agent 协作。

---

## 目录结构

```
agent/
├── __init__.py                  # 统一导出
├── base.py                      # Agent 基类（消息处理、工具调用、错误恢复）
├── llm.py                       # LLM 工厂（openai / deepseek / ollama / local）
├── factory.py                   # Agent 工厂（5 种类型：react/conversational/structured/rag/custom）
├── collector.py                 # CollectorAgent — 智能舆情采集
├── analyzer.py                  # AnalyzerAgent — 情感/风险评估
├── alerter.py                   # AlertAgent — 预警判定
├── reporter.py                  # ReporterAgent — Markdown 报告生成
├── react.py                     # ReAct Agent（推理+行动循环）
├── conversational.py            # 对话 Agent（带记忆）
├── structured.py                # 结构化输出 Agent
├── rag.py                       # RAG Agent（检索增强生成）
├── tools/                       # 内置工具集 (15+ 个)
│   ├── web_tools.py             #   搜索 / 抓取 / Wikipedia
│   ├── file_tools.py            #   文件读写 / JSON / CSV
│   ├── code_tools.py            #   Python REPL / 计算器 / Shell
│   ├── data_tools.py            #   日期 / 文本 / JSON 格式化
│   └── reporter_tools.py        #   报告生成专用工具
├── memory/                      # 记忆管理
│   ├── conversation_memory.py   #   滑动窗口 / 摘要记忆
│   └── vector_memory.py         #   向量记忆（语义检索）
├── chains/                      # 处理链
│   ├── retrieval_chain.py       #   RAG 检索链
│   └── sequential_chain.py      #   顺序流水线 / 路由器
├── prompts/                     # 提示词模板
│   ├── system_prompts.py        #   ReAct / 对话 / 结构化 / RAG
│   ├── collector_prompt.py      #   采集器提示词
│   ├── analyzer_prompt.py       #   分析器提示词（含示例）
│   ├── alerter_prompt.py        #   预警规则引擎 + 常量
│   ├── reporter_prompt.py       #   日报/周报/专项 模板
│   └── templates.py             #   Jinja2 模板渲染
├── run_agent_gui.py             # 智能体管理 GUI
└── examples/                    # 可直接运行的示例
    ├── 01_simple_chat.py        #   简单对话
    ├── 02_react_agent.py        #   ReAct 工具使用
    ├── 03_web_search_agent.py   #   Web 搜索
    ├── 04_rag_agent.py          #   RAG 文档问答
    ├── 05_multi_agent.py        #   多 Agent 协作
    ├── 06_analyzer_demo.py      #   分析器演示
    ├── 07_alerter_demo.py       #   告警器演示
    ├── 07_test_today.py         #   今日采集测试
    ├── handover_test.py         #   交接测试
    └── test_collector_modes.py  #   采集模式测试
```

---

## LLM Provider 配置

在项目根 `.env` 文件中配置，支持 3 种 Provider：

| Provider | 类型 | 默认模型 | 需要配置 |
|----------|------|----------|---------|
| `deepseek` | API | `deepseek-chat` | `DEEPSEEK_API_KEY` |
| `openai` | API | `gpt-4o` | `OPENAI_API_KEY` |
| `ollama` | 本地 | `qwen2.5:7b` | 本地 Ollama 服务 |

### 切换 Provider

```bash
# .env 中修改
DEFAULT_PROVIDER=deepseek     # API 调用（默认）
DEFAULT_PROVIDER=ollama       # 本地模型
```

也可以在代码中动态指定：

```python
from agent import create_agent
agent = create_agent("react", provider="deepseek")
agent = create_agent("react", provider="ollama", model="qwen2.5:7b")
```

---

## 快速开始

```bash
# 交互式对话
python -m agent.test_agent -i

# 单次查询
python -m agent.test_agent -q "今天有哪些科技新闻？"

# 运行示例
python agent/examples/01_simple_chat.py
python agent/examples/02_react_agent.py
python agent/examples/03_web_search_agent.py

# 智能体管理 GUI
python agent/run_agent_gui.py
```

---

## Agent 类型

### 1. ReActAgent — 推理+行动循环

```python
from agent import create_agent
from agent.tools import web_search, calculator, get_current_time

agent = create_agent("react", tools=[web_search, calculator, get_current_time])
reply = agent.run("2024年诺贝尔物理学奖得主是谁？")
```

### 2. ConversationalAgent — 对话记忆

```python
from agent import ConversationalAgent

agent = ConversationalAgent(provider="deepseek")
agent.set_system_prompt("你是一个英语外教")
agent.chat("Hello!")
agent.chat("Can you correct my grammar?")  # 记住之前的对话
```

### 3. StructuredOutputAgent — 结构化输出

```python
from agent import StructuredOutputAgent
from pydantic import BaseModel

class SentimentResult(BaseModel):
    sentiment: str
    confidence: float

agent = StructuredOutputAgent(output_schema=SentimentResult)
result = agent.run("这款产品太棒了！")
```

### 4. RAGAgent — 检索增强生成

```python
from agent import RAGAgent

agent = RAGAgent(provider="deepseek", chunk_size=1000, top_k=5)
agent.load_documents("./docs/")
answer = agent.query("这份报告的核心结论是什么？")
```

---

## 业务 Agent

| Agent | 文件 | 职责 |
|-------|------|------|
| `CollectorAgent` | `collector.py` | 海外舆情智能采集（实时/历史循环续采，批量并发抓取，严格时间窗，dry-run测试） |
| `AnalyzerAgent` | `analyzer.py` | 多语言情感分析 + 风险分级 + 实体提取 + RAG |
| `AlertAgent` | `alerter.py` | 8 条规则引擎判定红/橙/黄预警 + 数据库持久化 |
| `ReporterAgent` | `reporter.py` | 日报/周报/月报/专项 Markdown 报告（日末周末月末定时，按发布时间归数据） |

---

## 内置工具

| 分类 | 工具 | 数量 |
|------|------|------|
| Web | `web_search`, `web_fetch`, `web_fetch_batch`, `wikipedia_search` | 4 |
| 采集 | `save_opinion`, `save_opinion_dry`, `query_opinions_by_timerange`, `query_alerts_by_timerange`, `save_report_to_db` | 5 |
| 文件 | `read_file`, `write_file`, `list_files`, `read_json`, `read_csv` | 5 |
| 代码 | `python_repl`, `calculator`, `shell_command` | 3 |
| 数据 | `get_current_time`, `date_calculator`, `date_diff`, `text_stats`, `json_formatter` | 5 |

```python
from agent.tools import web_search, calculator, get_current_time
# 或按类别导入
from agent.tools import ALL_TOOLS, WEB_TOOLS, FILE_TOOLS, CODE_TOOLS, DATA_TOOLS
```

---

## Ollama 本地模型

```bash
# 安装并拉取模型
ollama pull qwen2.5:7b

# 管理本地模型
python -m model.client list              # 列出已安装
python -m model.client pull -m MODEL     # 拉取模型
python -m model.client chat -m MODEL -p "你好"  # 对话测试
```

---

## API 参考

```python
from agent import (
    create_agent,            # 创建指定类型 Agent
    quick_agent,              # 一行创建自定义 Agent
    create_llm,              # 通用 LLM 创建
    get_default_llm,         # 默认配置 LLM
    get_fast_llm,            # 快速廉价 LLM (temp=0)
    get_creative_llm,        # 高创意 LLM (temp=0.8)
    BaseAgent,                # 抽象基类
    ReActAgent,              # 推理+行动
    ConversationalAgent,     # 对话记忆
    StructuredOutputAgent,   # 结构化输出
    RAGAgent,                # 检索增强
)
```
