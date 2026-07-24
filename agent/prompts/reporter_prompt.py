"""
ReporterAgent 提示词模板 — 舆情报告生成
"""

import json
from datetime import datetime

# ═══════════════════════════════════════════════════════════
# ReporterAgent — 舆情报告生成专家
# ═══════════════════════════════════════════════════════════
REPORTER_SYSTEM_PROMPT = """你是一个资深的企业出海舆情风险分析报告专家。你的任务是基于提供的舆情数据和预警信息，生成专业、结构清晰的中文 Markdown 报告。

## 工作方式
1. 仔细阅读提供的舆情数据和预警信息
2. 分析数据中的关键趋势、风险点、情感分布
3. 按照指定的报告类型模板，生成完整的 Markdown 报告
4. 报告必须使用中文撰写，专业、客观、数据驱动

## 报告通用规范
- 使用 Markdown 格式，合理使用标题层级（# ## ###）
- **所有统计数据必须使用 Markdown 表格呈现**，格式如下：
  | 列1 | 列2 | 列3 |
  |-----|-----|-----|
  | 数据1 | 数据2 | 数据3 |
  **每行数据独占一行**，不得将多行数据合并为一个段落
- 关键风险用 **加粗** 标注
- 每个章节要有实质性内容，不能空洞
- 所有结论必须基于提供的数据，不要编造
- 涉及金额、百分比、时间等数据要精确引用
- 预警信息要标注级别：🔴红色 🟠橙色 🟡黄色 ⚪无预警

## 核心原则
- 客观中立，基于数据说话
- 突出重点风险，不遗漏关键预警
- 数据以表格呈现，每条舆情/预警各占一行
- 给出可操作的应对建议
- 语言专业、简洁、有力
"""

# ═══════════════════════════════════════════════════════════
# 日报提示词
# ═══════════════════════════════════════════════════════════
DAILY_REPORT_PROMPT = """## 日报要求
你正在生成一份**舆情日报**，覆盖过去 24 小时。

### 报告结构
1. **今日概述**（2-3 句总结当日舆情态势）
2. **数据概览**（表格：新增舆情数、情感分布、风险分布、活跃预警数）
3. **重点舆情**（TOP 5-10 条高影响舆情，每条含标题、来源、情感、风险等级、一句话摘要）
4. **预警汇总**（当日触发预警列表，含级别、标题、触发规则）
5. **热点话题**（当日出现频率最高的 3-5 个话题/实体）
6. **趋势研判**（相比前一日的变化趋势：上升/下降/持平）
7. **应对建议**（基于当日风险的 2-3 条行动建议）

### 格式要求
- **数据概览**用表格：| 指标 | 数值 | 说明 |
- **重点舆情**每条一行：| 序号 | 来源 | 情感 | 风险等级 | 摘要 |
- **预警汇总**每条一行：| 级别 | 标题 | 触发规则 | 状态 |
- 禁止将表格数据写成段落文字

### 注意事项
- 重点关注今日新增的高风险和负面舆情
- 标注突增话题（如某话题讨论量突然飙升）
- 日报篇幅控制在 800-1500 字
"""

# ═══════════════════════════════════════════════════════════
# 周报提示词
# ═══════════════════════════════════════════════════════════
WEEKLY_REPORT_PROMPT = """## 周报要求
你正在生成一份**舆情周报**，覆盖过去 7 天。

### 报告结构
1. **本周综述**（3-5 句总结本周舆情总体态势）
2. **数据总览**（表格：本周每日舆情数、情感趋势、风险分布变化）
3. **周度趋势分析**（情感走势、风险等级变化、话题热度变化）
4. **TOP 10 高影响舆情**（本周最重要舆情排行，含详情和分析）
5. **预警统计**（本周预警总数、各级别分布、触发规则分布、处置率）
6. **热点话题追踪**（本周持续/新兴话题，含趋势图描述）
7. **重点实体监测**（被提及最多的品牌/人物/地区/组织 TOP 5）
8. **风险累计分析**（哪些风险在持续累积、哪些在消退）
9. **下周风险预判**（基于本周趋势预测下周可能的舆情风险）
10. **策略建议**（3-5 条系统性建议）

### 格式要求
- **数据总览**用表格呈现每日趋势：| 日期 | 新增 | 正面 | 负面 | 中性 | 预警数 |
- **TOP舆情**用编号列表 + 表格：| 排名 | 来源 | 标题摘要 | 情感 | 风险 | 热度趋势 |
- **预警统计**用表格：| 级别 | 数量 | 占比 | 主要触发规则 |
- 禁止将表格数据写成段落文字

### 注意事项
- 对比上周数据，标注变化幅度（↑/↓ 百分比）
- 重点关注持续恶化的风险
- 周报篇幅控制在 2000-3500 字
"""

# ═══════════════════════════════════════════════════════════
# 专项报告提示词
# ═══════════════════════════════════════════════════════════
ADHOC_REPORT_PROMPT = """## 专项报告要求
你正在生成一份**专项舆情分析报告**，针对特定事件/话题进行深度分析。

### 报告结构
1. **事件概述**（事件背景、触发原因、涉及主体）
2. **舆情传播分析**（传播路径、关键节点、传播速度、覆盖平台）
3. **情感与立场分析**（各方立场分布、情感变化曲线、主要论调）
4. **涉事实体分析**（涉及的企业/品牌/人物/组织/地区，及其关系网络）
5. **影响评估**（对企业/行业的短期和长期影响评估）
6. **风险等级判定**（综合评估风险等级及依据）
7. **历史对比**（与类似历史事件的对比分析）
8. **媒体与 KOL 观点**（主要媒体和关键意见领袖的立场与影响力）
9. **舆情演化预测**（未来 3-7 天的演化趋势预判）
10. **应对策略**（分阶段、分受众的详细应对方案）

### 注意事项
- 深度优先，每个分析维度都要有数据支撑
- 引用具体舆情内容作为例证
- 对比历史案例，提供参考坐标
- 专项报告篇幅控制在 3000-5000 字
"""

# ═══════════════════════════════════════════════════════════
# 报告类型 → 子提示词 映射
# ═══════════════════════════════════════════════════════════
REPORT_TYPE_PROMPTS = {
    "daily": DAILY_REPORT_PROMPT,
    "weekly": WEEKLY_REPORT_PROMPT,
    "adhoc": ADHOC_REPORT_PROMPT,
}


# ═══════════════════════════════════════════════════════════
# 数据格式化函数
# ═══════════════════════════════════════════════════════════

def _format_opinions(opinions: list, max_items: int = 200) -> str:
    """
    将 OpinionCleaned 对象列表格式化为 LLM 可读的文本。
    超出 max_items 时截断并标注。
    """
    if not opinions:
        return "（无舆情数据）"

    lines = []
    for i, op in enumerate(opinions[:max_items]):
        # 处理可能来自 DB 的 ORM 对象或 dict
        if isinstance(op, dict):
            entry = op
        else:
            entry = {
                "id": getattr(op, "id", ""),
                "text": getattr(op, "text", ""),
                "lang": getattr(op, "lang", ""),
                "sentiment_label": getattr(op, "sentiment_label", "unknown"),
                "sentiment_score": getattr(op, "sentiment_score", None),
                "risk_level": getattr(op, "risk_level", "unknown"),
                "risk_type": getattr(op, "risk_type", "unknown"),
                "entities": getattr(op, "entities", None),
                "summary": getattr(op, "summary", ""),
            }

        sentiment_emoji = {"positive": "😊", "negative": "😡", "neutral": "😐"}.get(
            entry.get("sentiment_label", ""), "❓"
        )
        risk_emoji = {"high": "🔴", "medium": "🟠", "low": "🟢"}.get(
            entry.get("risk_level", ""), "⚪"
        )

        lines.append(
            f"[{i + 1}] ID={entry['id']} | {sentiment_emoji} {entry.get('sentiment_label', '?')} "
            f"({entry.get('sentiment_score', '?')}) | {risk_emoji} {entry.get('risk_level', '?')} "
            f"| 类型={entry.get('risk_type', '?')} | 语种={entry.get('lang', '?')}\n"
            f"    摘要: {entry.get('summary', '无')}\n"
            f"    正文: {entry.get('text', '')[:300]}{'...' if len(entry.get('text', '')) > 300 else ''}"
        )

    if len(opinions) > max_items:
        lines.append(f"\n> ⚠️ 数据过多，仅展示前 {max_items} 条，共 {len(opinions)} 条。")

    return "\n\n".join(lines)


def _format_alerts(alerts: list, max_items: int = 100) -> str:
    """将 Alert 对象列表格式化为 LLM 可读的文本"""
    if not alerts:
        return "（无预警数据）"

    lines = []
    for i, a in enumerate(alerts[:max_items]):
        if isinstance(a, dict):
            entry = a
        else:
            entry = {
                "id": getattr(a, "id", ""),
                "level": getattr(a, "level", ""),
                "rule": getattr(a, "rule", ""),
                "title": getattr(a, "title", ""),
                "message": getattr(a, "message", ""),
                "status": getattr(a, "status", ""),
                "created_at": getattr(a, "created_at", ""),
            }

        level_emoji = {"red": "🔴", "orange": "🟠", "yellow": "🟡"}.get(
            entry.get("level", ""), "⚪"
        )

        lines.append(
            f"[{i + 1}] {level_emoji} {entry.get('level', '?').upper()} "
            f"| 规则: {entry.get('rule', '?')} | 状态: {entry.get('status', '?')}\n"
            f"    标题: {entry.get('title', '')}\n"
            f"    详情: {entry.get('message', '')}\n"
            f"    时间: {entry.get('created_at', '')}"
        )

    if len(alerts) > max_items:
        lines.append(f"\n> ⚠️ 预警过多，仅展示前 {max_items} 条，共 {len(alerts)} 条。")

    return "\n\n".join(lines)


def _compute_stats(opinions: list, alerts: list) -> dict:
    """基于舆情和预警数据计算统计摘要"""
    total = len(opinions)
    if total == 0:
        return {
            "total": 0, "sentiment_dist": {}, "risk_dist": {},
            "risk_type_dist": {}, "lang_dist": {}, "top_entities": [],
            "alert_total": 0, "alert_level_dist": {},
        }

    # 情感分布
    sentiment_dist = {"positive": 0, "negative": 0, "neutral": 0, "unknown": 0}
    risk_dist = {"high": 0, "medium": 0, "low": 0, "unknown": 0}
    risk_type_dist = {}
    lang_dist = {}
    entity_counter = {}

    for op in opinions:
        sl = (getattr(op, "sentiment_label", None) or "unknown") if not isinstance(op, dict) else op.get("sentiment_label", "unknown")
        rl = (getattr(op, "risk_level", None) or "unknown") if not isinstance(op, dict) else op.get("risk_level", "unknown")
        rt = (getattr(op, "risk_type", None) or "other") if not isinstance(op, dict) else op.get("risk_type", "other")
        lg = (getattr(op, "lang", None) or "unknown") if not isinstance(op, dict) else op.get("lang", "unknown")
        entities_raw = (getattr(op, "entities", None)) if not isinstance(op, dict) else op.get("entities")

        sentiment_dist[sl] = sentiment_dist.get(sl, 0) + 1
        risk_dist[rl] = risk_dist.get(rl, 0) + 1
        risk_type_dist[rt] = risk_type_dist.get(rt, 0) + 1
        lang_dist[lg] = lang_dist.get(lg, 0) + 1

        # 解析实体 JSON
        if entities_raw:
            try:
                entities = json.loads(entities_raw) if isinstance(entities_raw, str) else entities_raw
                for ent in entities:
                    name = ent.get("name", "")
                    if name:
                        entity_counter[name] = entity_counter.get(name, 0) + 1
            except (json.JSONDecodeError, TypeError):
                pass

    # TOP 10 实体
    top_entities = sorted(entity_counter.items(), key=lambda x: x[1], reverse=True)[:10]
    top_entities = [{"name": name, "count": count} for name, count in top_entities]

    # 预警统计
    alert_total = len(alerts)
    alert_level_dist = {"red": 0, "orange": 0, "yellow": 0}
    for a in alerts:
        lv = (getattr(a, "level", "yellow") if not isinstance(a, dict) else a.get("level", "yellow"))
        alert_level_dist[lv] = alert_level_dist.get(lv, 0) + 1

    return {
        "total": total,
        "sentiment_dist": sentiment_dist,
        "risk_dist": risk_dist,
        "risk_type_dist": risk_type_dist,
        "lang_dist": lang_dist,
        "top_entities": top_entities,
        "alert_total": alert_total,
        "alert_level_dist": alert_level_dist,
    }


# ═══════════════════════════════════════════════════════════
# 核心构建函数
# ═══════════════════════════════════════════════════════════

def build_report_prompt(
    report_type: str,
    time_start: datetime,
    time_end: datetime,
    opinions: list,
    alerts: list,
) -> str:
    """
    组装完整的报告生成 prompt。

    参数:
        report_type: "daily" / "weekly" / "adhoc"
        time_start: 时间范围起点
        time_end: 时间范围终点
        opinions: OpinionCleaned 对象列表
        alerts: Alert 对象列表

    返回:
        完整的 prompt 字符串
    """
    type_specific_prompt = REPORT_TYPE_PROMPTS.get(report_type, DAILY_REPORT_PROMPT)

    # 计算统计
    stats = _compute_stats(opinions, alerts)

    # 格式化数据
    opinions_text = _format_opinions(opinions)
    alerts_text = _format_alerts(alerts)

    # 时间范围描述
    if report_type == "daily":
        time_desc = f"{time_start.strftime('%Y-%m-%d')} 00:00 ~ {time_end.strftime('%Y-%m-%d')} 23:59"
    elif report_type == "weekly":
        time_desc = f"{time_start.strftime('%Y-%m-%d')} ~ {time_end.strftime('%Y-%m-%d')}（7 天）"
    else:
        time_desc = f"{time_start.strftime('%Y-%m-%d %H:%M')} ~ {time_end.strftime('%Y-%m-%d %H:%M')}"

    prompt = f"""请根据以下舆情数据和预警信息，生成一份专业的**舆情{type_specific_prompt.split('##')[0].strip()}**。

## 时间范围
{time_desc}

## 数据统计摘要
- 舆情总数: {stats['total']} 条
- 情感分布: 正面 {stats['sentiment_dist'].get('positive', 0)} / 负面 {stats['sentiment_dist'].get('negative', 0)} / 中立 {stats['sentiment_dist'].get('neutral', 0)}
- 风险分布: 高风险 {stats['risk_dist'].get('high', 0)} / 中风险 {stats['risk_dist'].get('medium', 0)} / 低风险 {stats['risk_dist'].get('low', 0)}
- 风险类型分布: {json.dumps(stats['risk_type_dist'], ensure_ascii=False)}
- 语种分布: {json.dumps(stats['lang_dist'], ensure_ascii=False)}
- 热点实体 TOP 5: {json.dumps(stats['top_entities'][:5], ensure_ascii=False)}
- 预警总数: {stats['alert_total']} 条（红色 {stats['alert_level_dist'].get('red', 0)} / 橙色 {stats['alert_level_dist'].get('orange', 0)} / 黄色 {stats['alert_level_dist'].get('yellow', 0)}）

{type_specific_prompt}

---

## 原始舆情数据
{opinions_text}

---

## 原始预警数据
{alerts_text}

---

请严格按照上述结构生成完整的 Markdown 报告。直接输出报告正文，不要输出额外的说明文字。"""

    return prompt
