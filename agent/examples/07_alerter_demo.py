#!/usr/bin/env python3
"""
示例 7：AlertAgent 预警模块演示
=======================================

演示内容:
  1. 规则引擎测试 — 各种风险组合对应的预警等级
  2. 单条分析结果评估 — 手动传入分析结果
  3. 自动流水线 — 文本分析 → 预警 (需要 LLM API Key)
  4. 批量预警评估
  5. 预警统计查询

运行方式:
  python agent/examples/07_alerter_demo.py

注意:
  - LLM 增强需要配置 .env 中的 API Key
  - 不配置 API Key 也能演示规则引擎（使用模板消息）
"""

import sys
import os

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from dotenv import load_dotenv
load_dotenv()


def print_sep(title: str):
    print()
    print("=" * 65)
    print(f"  {title}")
    print("=" * 65)


def print_alert(alert: dict, index: int = 0):
    """格式化打印预警结果"""
    if alert is None:
        print(f"  [{index}] ✅ 无需预警（绿色通行）")
        return

    emoji = {"red": "🔴", "orange": "🟠", "yellow": "🟡"}.get(alert["level"], "⚪")
    print(f"\n  [{index}] {emoji} {alert.get('title', '')}")
    print(f"      等级: {alert['level'].upper()} | 规则: {alert['rule']}")
    if alert.get("opinion_id"):
        print(f"      关联 opinion_id: {alert['opinion_id']}")
    if alert.get("alert_id"):
        print(f"      alert_id: {alert['alert_id']} (已写入数据库)")
    if alert.get("suggestion"):
        print(f"      建议: {alert['suggestion'][:80]}...")
    if alert.get("impact_scope"):
        print(f"      影响: {alert['impact_scope'][:80]}...")


# ═══════════════════════════════════════════════════════════
# 1. 规则引擎测试
# ═══════════════════════════════════════════════════════════

def demo_rule_engine():
    """测试规则引擎在各种输入下的表现"""
    print_sep("步骤 1：规则引擎测试")

    from agent.alerter import AlertAgent

    alerter = AlertAgent(
        use_llm_enhance=False,  # 不使用 LLM，只测试规则
        auto_save=False,        # 不写入数据库
    )

    # 构造各种测试用例
    test_cases = [
        ("🔴 高+负 — 应触发红色预警", {
            "sentiment_label": "negative", "sentiment_score": 0.92,
            "risk_level": "high", "risk_type": "environmental",
            "entities": [{"name": "青山矿业", "type": "brand"}],
            "summary": "印尼青山矿业污染被环保组织指控导致水源重金属超标",
        }),
        ("🔴 高+中+政治 — 应触发红色预警", {
            "sentiment_label": "neutral", "sentiment_score": 0.6,
            "risk_level": "high", "risk_type": "political",
            "entities": [],
            "summary": "美国政府正在审查中资企业在美科技投资案",
        }),
        ("🟠 高+中+环保 — 应触发橙色预警", {
            "sentiment_label": "neutral", "sentiment_score": 0.5,
            "risk_level": "high", "risk_type": "environmental",
            "entities": [],
            "summary": "巴西环保组织对某中资企业进行环境评估调查",
        }),
        ("🟠 中+负+劳工 — 应触发橙色预警", {
            "sentiment_label": "negative", "sentiment_score": 0.78,
            "risk_level": "medium", "risk_type": "labor",
            "entities": [{"name": "富士康", "type": "brand"}],
            "summary": "工人集体罢工要求改善工作条件和提高薪资待遇",
        }),
        ("🟡 中+负+其他 — 应触发黄色预警", {
            "sentiment_label": "negative", "sentiment_score": 0.65,
            "risk_level": "medium", "risk_type": "other",
            "entities": [],
            "summary": "合作伙伴对合同条款提出异议",
        }),
        ("🟡 中+中 — 应触发黄色预警", {
            "sentiment_label": "neutral", "sentiment_score": 0.4,
            "risk_level": "medium", "risk_type": "quality",
            "entities": [],
            "summary": "媒体报道某品牌手机在新兴市场份额变化",
        }),
        ("🟡 低+负 — 应触发黄色预警", {
            "sentiment_label": "negative", "sentiment_score": 0.3,
            "risk_level": "low", "risk_type": "quality",
            "entities": [],
            "summary": "个别消费者投诉产品包装易破损",
        }),
        ("✅ 低+中 — 无需预警", {
            "sentiment_label": "neutral", "sentiment_score": 0.2,
            "risk_level": "low", "risk_type": "other",
            "entities": [],
            "summary": "某中资企业在非洲承建公路项目进展顺利",
        }),
        ("✅ 中+正 — 无需预警", {
            "sentiment_label": "positive", "sentiment_score": 0.85,
            "risk_level": "medium", "risk_type": "other",
            "entities": [{"name": "比亚迪", "type": "brand"}],
            "summary": "比亚迪海外销量同比增长150%",
        }),
        ("✅ 低+正 — 无需预警", {
            "sentiment_label": "positive", "sentiment_score": 0.9,
            "risk_level": "low", "risk_type": "other",
            "entities": [{"name": "华为", "type": "brand"}],
            "summary": "华为与沙特运营商签署数字化转型合作协议",
        }),
    ]

    for label, case in test_cases:
        result = alerter.evaluate(case)
        emoji = "🔴" if result and result["level"] == "red" else (
                "🟠" if result and result["level"] == "orange" else (
                "🟡" if result and result["level"] == "yellow" else "✅"))
        print(f"  {emoji} {label}")
        if result:
            print(f"       → 等级: {result['level']}, 规则: {result['rule']}")
            print(f"       → 标题: {result['title'][:60]}")
        else:
            print(f"       → 无预警")

    print()
    print(f"  ✅ 规则引擎测试完成")


# ═══════════════════════════════════════════════════════════
# 2. 单条分析结果评估
# ═══════════════════════════════════════════════════════════

def demo_single_evaluation():
    """演示传入分析结果 → 预警（含 LLM 增强）"""
    print_sep("步骤 2：单条分析结果评估（LLM 增强）")

    from agent.alerter import AlertAgent

    alerter = AlertAgent(
        use_llm_enhance=True,    # 尝试 LLM 增强（失败则回退模板）
        auto_save=False,         # 演示模式，不写数据库
    )

    # 模拟 AnalyzerAgent 的分析结果
    analysis = {
        "sentiment_label": "negative",
        "sentiment_score": 0.88,
        "risk_level": "high",
        "risk_type": "labor",
        "entities": [
            {"name": "Shein", "type": "brand"},
            {"name": "美国", "type": "region"},
        ],
        "summary": "媒体报道Shein在美工厂被曝存在强迫劳动和严重超时加班问题",
    }

    print(f"\n📊 输入分析结果:")
    print(f"  情感: {analysis['sentiment_label']} ({analysis['sentiment_score']})")
    print(f"  风险: {analysis['risk_level']} / 类型: {analysis['risk_type']}")
    print(f"  摘要: {analysis['summary']}")

    result = alerter.evaluate(analysis)
    print_alert(result, 1)

    if result:
        print(f"\n  完整预警消息:")
        print(f"  ┌{'─'*55}┐")
        for line in result.get("message", "").split("\n"):
            print(f"  │ {line:<53} │")
        print(f"  └{'─'*55}┘")


# ═══════════════════════════════════════════════════════════
# 3. 自动流水线: 文本分析 → 预警
# ═══════════════════════════════════════════════════════════

def demo_auto_pipeline():
    """演示完整流水线: 文本 → 分析 → 预警"""
    print_sep("步骤 3：自动流水线（文本 → 分析 → 预警）")

    from agent.alerter import AlertAgent
    from agent.analyzer import AnalyzerAgent

    # 检查 API Key
    from utils.helpers import check_env
    env = check_env()
    has_key = any(info["configured"] for info in env.values())

    if not has_key:
        print("  ⚠️ 未检测到 API Key，跳过流水线演示")
        print("  请配置 .env 中的 DEEPSEEK_API_KEY")
        return

    # 创建 AnalyzerAgent
    analyzer = AnalyzerAgent(
        use_knowledge_base=False,
        temperature=0.1,
    )

    # 创建 AlertAgent（带分析器）
    alerter = AlertAgent(
        analyzer=analyzer,
        use_llm_enhance=True,
        auto_save=False,
    )

    # 测试文本
    text = (
        "印尼环保组织今日发布调查报告，指控某中资镍矿企业在苏拉威西岛"
        "的冶炼厂未经处理直接向河流排放工业废水，导致下游20公里范围内"
        "水源重金属严重超标。当地村民表示近三个月已有大量鱼类死亡，"
        "部分村民出现皮肤溃烂症状。该企业回应称正在自查，但环保组织"
        "认为其态度消极。印尼环境部已介入调查。"
    )

    print(f"\n📝 输入文本:")
    print(f"  {text[:80]}...")

    result = alerter.analyze_and_alert(text)

    if result:
        print_alert(result, 1)
        print(f"\n  预警消息:")
        print(f"  ┌{'─'*55}┐")
        for line in result.get("message", "").split("\n"):
            print(f"  │ {line:<53} │")
        print(f"  └{'─'*55}┘")
        if result.get("suggestion"):
            print(f"\n  💡 处置建议:")
            print(f"  {result['suggestion']}")
    else:
        print("  ✅ 无需预警")


# ═══════════════════════════════════════════════════════════
# 4. 批量预警评估
# ═══════════════════════════════════════════════════════════

def demo_batch_alert():
    """演示批量预警评估"""
    print_sep("步骤 4：批量预警评估")

    from agent.alerter import AlertAgent

    alerter = AlertAgent(
        use_llm_enhance=False,
        auto_save=False,
    )

    # 构造多组分析结果
    test_analyses = [
        {   # 红色: 高+负
            "sentiment_label": "negative", "sentiment_score": 0.9,
            "risk_level": "high", "risk_type": "quality",
            "entities": [{"name": "小米", "type": "brand"}],
            "summary": "小米在印度销售的产品被指控存在严重安全隐患",
        },
        {   # 橙色: 中+负+劳工
            "sentiment_label": "negative", "sentiment_score": 0.7,
            "risk_level": "medium", "risk_type": "labor",
            "entities": [{"name": "华为", "type": "brand"}],
            "summary": "华为海外员工投诉工作签证问题",
        },
        {   # 黄色: 低+负
            "sentiment_label": "negative", "sentiment_score": 0.4,
            "risk_level": "low", "risk_type": "other",
            "entities": [],
            "summary": "某小型供应商交货延迟",
        },
        {   # 无需预警: 低+中
            "sentiment_label": "neutral", "sentiment_score": 0.2,
            "risk_level": "low", "risk_type": "other",
            "entities": [],
            "summary": "TCL在巴西电视市场份额数据更新",
        },
        {   # 橙色: 高+中+政治
            "sentiment_label": "neutral", "sentiment_score": 0.55,
            "risk_level": "high", "risk_type": "political",
            "entities": [{"name": "欧盟", "type": "organization"}],
            "summary": "欧盟正起草针对中国跨境电商平台的新监管法规",
        },
    ]

    # 批量评估
    results = alerter.evaluate_batch(test_analyses)

    # 统计
    alert_count = sum(1 for r in results if r is not None)
    print(f"\n  共处理 {len(results)} 条，触发预警 {alert_count} 条\n")

    for i, result in enumerate(results):
        print_alert(result, i + 1)

    # 按等级汇总
    print(f"\n  汇总:")
    by_level = {}
    for r in results:
        if r:
            by_level[r["level"]] = by_level.get(r["level"], 0) + 1
    for level in ["red", "orange", "yellow"]:
        count = by_level.get(level, 0)
        emoji = {"red": "🔴", "orange": "🟠", "yellow": "🟡"}[level]
        print(f"    {emoji} {level.upper()}: {count} 条")


# ═══════════════════════════════════════════════════════════
# 5. 预警统计查询
# ═══════════════════════════════════════════════════════════

def demo_alert_stats():
    """演示预警统计查询（如果数据库有数据）"""
    print_sep("步骤 5：预警统计查询")

    from agent.alerter import AlertAgent

    stats = AlertAgent.get_stats()
    if "error" in stats:
        print(f"  ⚠️ 获取统计失败: {stats['error']}")
        return

    print(f"\n  总预警数: {stats.get('total', 0)}")
    print(f"  活跃预警: {stats.get('active', 0)}")
    print(f"\  按等级分布:")
    for level in ["red", "orange", "yellow"]:
        count = stats.get("by_level", {}).get(level, 0)
        emoji = {"red": "🔴", "orange": "🟠", "yellow": "🟡"}[level]
        print(f"    {emoji} {level.upper()}: {count}")


# ═══════════════════════════════════════════════════════════
# 主流程
# ═══════════════════════════════════════════════════════════

def main():
    print()
    print("╔══════════════════════════════════════════════════════════╗")
    print("║        🚨  AlertAgent 预警模块演示                       ║")
    print("║        舆情风险 — 三级预警自动判定                       ║")
    print("╚══════════════════════════════════════════════════════════╝")
    print()
    print("  项目: 企业出海舆情风险监测系统")
    print("  角色: C（模型与智能分析）")
    print(f"  时间: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print()

    # 执行演示
    try:
        demo_rule_engine()
        demo_single_evaluation()
        demo_auto_pipeline()
        demo_batch_alert()
        demo_alert_stats()
    except Exception as e:
        print(f"\n❌ 演示出错: {e}")
        import traceback
        traceback.print_exc()
        return

    # 完成
    print()
    print("=" * 65)
    print("  ✅ 演示完成")
    print()
    print("  总结:")
    print("  📄 agent/alerter.py              — AlertAgent（预警 Agent）")
    print("  📄 agent/examples/07_alerter_demo.py — 本演示脚本")
    print()
    print("  预警规则说明:")
    print("  🔴 红色预警: 高风险+负面 | 高风险+中性+政治/劳工")
    print("  🟠 橙色预警: 高风险+中性(其他) | 中风险+负面+严重类型")
    print("  🟡 黄色预警: 中风险+负面(其他) | 中风险+中性 | 低风险+负面")
    print("  ✅ 无预警:   低/中风险+正面 | 低风险+中性")
    print()
    print("  部署运行: cd opinion_risk_system && python agent/examples/07_alerter_demo.py")
    print("=" * 65)


if __name__ == "__main__":
    main()
