"""
提示词模板 — 使用 Jinja2 模板引擎
支持变量替换、条件渲染、循环等
"""

from jinja2 import Template, Environment, BaseLoader

# 简单的模板环境
_env = Environment(loader=BaseLoader())

# ═══════════════════════════════════════════════════════════
# 通用模板
# ═══════════════════════════════════════════════════════════

CHAT_TEMPLATE = """## 对话
{% for msg in messages %}
**{{ msg.role }}**: {{ msg.content[:200] }}{% if msg.content|length > 200 %}...{% endif %}
{% endfor %}
---
## 用户最新消息
{{ user_message }}

请回复："""


RAG_QUERY_TEMPLATE = """你是一个知识库问答助手。基于以下文档片段回答问题。

## 已知信息
{% for doc in documents %}
---
来源: {{ doc.metadata.get('source', '未知') }}
内容: {{ doc.page_content }}
{% endfor %}

## 问题
{{ question }}

## 要求
- 基于上述文档内容回答
- 如果文档中没有相关信息，请明确说明
- 引用时注明来源
- 回答使用中文
"""


SUMMARY_TEMPLATE = """请对以下内容进行摘要。

## 原始内容
{{ content }}

## 摘要要求
- 控制在 {{ max_length | default(200) }} 字以内
- 保留关键信息和数据
- 使用中文
{% if focus %}
- 重点关注：{{ focus }}
{% endif %}
"""


EXTRACT_TEMPLATE = """请从以下文本中提取信息。

## 提取目标
{{ instruction }}

## 输出格式
```json
{{ schema_json }}
```

## 文本
{{ text }}

## 要求
- 严格按照指定的 JSON Schema 输出
- 无法确定的字段用 null
- 只输出 JSON，不要有其他内容
"""


PLAN_TEMPLATE = """你是一个任务规划助手。请为用户的目标制定详细的执行计划。

## 用户目标
{{ goal }}

## 约束条件
{% if constraints %}
{% for c in constraints %}
- {{ c }}
{% endfor %}
{% else %}
- 无特殊约束
{% endif %}

## 可用资源
{% if resources %}
{% for r in resources %}
- {{ r }}
{% endfor %}
{% else %}
- 通用工具和知识
{% endif %}

## 输出要求
请制定一个分步骤的执行计划，包括：
1. 每个步骤的具体任务
2. 预估时间
3. 所需工具/资源
4. 检查点/里程碑
5. 风险评估
"""


# ═══════════════════════════════════════════════════════════
# 辅助函数
# ═══════════════════════════════════════════════════════════

def render_template(template_str: str, **kwargs) -> str:
    """渲染 Jinja2 模板"""
    template = _env.from_string(template_str)
    return template.render(**kwargs)


def render_prompt(template_name: str, **kwargs) -> str:
    """按名称渲染预设模板"""
    templates = {
        "chat": CHAT_TEMPLATE,
        "rag_query": RAG_QUERY_TEMPLATE,
        "summary": SUMMARY_TEMPLATE,
        "extract": EXTRACT_TEMPLATE,
        "plan": PLAN_TEMPLATE,
    }
    template_str = templates.get(template_name, template_name)
    return render_template(template_str, **kwargs)


def build_messages_prompt(messages: list, user_message: str) -> str:
    """构建带历史的消息提示"""
    return render_prompt("chat", messages=messages, user_message=user_message)


def build_rag_prompt(documents: list, question: str) -> str:
    """构建 RAG 查询提示"""
    return render_prompt("rag_query", documents=documents, question=question)
