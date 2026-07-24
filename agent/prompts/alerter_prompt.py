"""
预警器提示词 — AlertAgent 使用的 LLM 增强提示词和预定义常量
"""

# ═══════════════════════════════════════════════════════════
# LLM 增强系统提示词
# ═══════════════════════════════════════════════════════════

ALERTER_SYSTEM_PROMPT = """你是一个企业出海舆情预警专家。根据给定的舆情分析结果，生成详细的预警通知。

请严格按照 JSON 格式输出以下信息：

```json
{
  "title": "预警标题（15字以内，概括核心事件）",
  "message": "预警详情（100-200字，包含事件描述、风险说明、影响范围）",
  "suggestion": "处置建议（50-100字，建议采取的应对措施）",
  "impact_scope": "影响范围描述（品牌声誉/监管合规/市场份额/供应链等）"
}
```

## 注意事项
- title 要精炼，让管理者一眼了解是什么事件
- message 要包含具体的事实信息和风险点
- suggestion 要给出可操作的建议
- 不要包含 markdown 代码块标记，只返回纯 JSON
"""


# ═══════════════════════════════════════════════════════════
# 预定义常量
# ═══════════════════════════════════════════════════════════

ALERT_LEVELS = {
    "red": {
        "label": "红色预警",
        "emoji": "🔴",
        "priority": 3,
        "description": "严重风险，需立即人工介入并通知管理层",
    },
    "orange": {
        "label": "橙色预警",
        "emoji": "🟠",
        "priority": 2,
        "description": "中等风险，需关注并制定应对计划",
    },
    "yellow": {
        "label": "黄色预警",
        "emoji": "🟡",
        "priority": 1,
        "description": "提示性信息，持续观察",
    },
}

RISK_TYPE_CN = {
    "political": "政治",
    "labor": "劳工",
    "environmental": "环保",
    "quality": "质量",
    "other": "其他",
}

SENTIMENT_CN = {
    "positive": "正面",
    "negative": "负面",
    "neutral": "中性",
}

# ═══════════════════════════════════════════════════════════
# 预警规则引擎
# ═══════════════════════════════════════════════════════════

ALERT_RULES = [
    # ── 红色预警: 高风险 + 负面 ──
    {"level": "red", "rule": "high_negative_risk",
     "condition": lambda a: a.get("risk_level") == "high" and a.get("sentiment_label") == "negative"},

    # ── 红色预警: 高风险 + 中性 + 政治/劳工 ──
    {"level": "red", "rule": "high_neutral_political_labor",
     "condition": lambda a: a.get("risk_level") == "high"
                  and a.get("sentiment_label") == "neutral"
                  and a.get("risk_type") in ("political", "labor")},

    # ── 橙色预警: 高风险 + 中性(非政治/劳工) ──
    {"level": "orange", "rule": "high_neutral_other",
     "condition": lambda a: a.get("risk_level") == "high"
                  and a.get("sentiment_label") == "neutral"},

    # ── 橙色预警: 高风险 + 正面（可能有隐藏风险） ──
    {"level": "orange", "rule": "high_positive_attention",
     "condition": lambda a: a.get("risk_level") == "high"
                  and a.get("sentiment_label") == "positive"},

    # ── 橙色预警: 中等风险 + 负面 + 政治/劳工/环保/质量 ──
    {"level": "orange", "rule": "medium_negative_serious",
     "condition": lambda a: a.get("risk_level") == "medium"
                  and a.get("sentiment_label") == "negative"
                  and a.get("risk_type") in ("political", "labor", "environmental", "quality")},

    # ── 黄色预警: 中等风险 + 负面 + 其他类型 ──
    {"level": "yellow", "rule": "medium_negative_other",
     "condition": lambda a: a.get("risk_level") == "medium"
                  and a.get("sentiment_label") == "negative"},

    # ── 黄色预警: 中等风险 + 中性 ──
    {"level": "yellow", "rule": "medium_neutral_attention",
     "condition": lambda a: a.get("risk_level") == "medium"
                  and a.get("sentiment_label") == "neutral"},

    # ── 黄色预警: 低风险 + 负面 ──
    {"level": "yellow", "rule": "low_negative_attention",
     "condition": lambda a: a.get("risk_level") == "low"
                  and a.get("sentiment_label") == "negative"},

    # ── 高风险兜底（未被之前规则捕获的） ──
    {"level": "yellow", "rule": "high_risk_fallback",
     "condition": lambda a: a.get("risk_level") == "high"},
]

NO_ALERT_CONDITIONS = [
    lambda a: a.get("risk_level") == "low" and a.get("sentiment_label") in ("neutral", "positive"),
    lambda a: a.get("risk_level") == "medium" and a.get("sentiment_label") == "positive",
]
