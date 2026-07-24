#!/usr/bin/env python3
"""
今日成果完整测试 — AnalyzerAgent + RAG 知识库 + tweets.db 批量验证
=================================================================

运行方式:
  cd opinion_risk_system
  python agent/examples/07_test_today.py

测试内容:
  1. AnalyzerAgent 单条分析（中/英文）
  2. RAG 知识库相似案例检索
  3. tweets.db 批量分析 + 准确率验证
  4. 分析结果回填数据库
"""

import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
sys.stdout.reconfigure(encoding="utf-8")

from dotenv import load_dotenv
load_dotenv()

# 代理和HF镜像（用于知识库embedding）
os.environ.setdefault("HTTP_PROXY", "http://127.0.0.1:7890")
os.environ.setdefault("HTTPS_PROXY", "http://127.0.0.1:7890")
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"


def print_sep(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


# ═══════════════════════════════════════════════════════════
# 测试1: AnalyzerAgent 单条分析
# ═══════════════════════════════════════════════════════════

def test_single_analysis():
    print_sep("测试1: AnalyzerAgent 单条分析")

    from agent.analyzer import AnalyzerAgent

    agent = AnalyzerAgent(
        use_knowledge_base=True,
        temperature=0.1,
    )

    # 中文文本
    text_zh = (
        "印尼环保组织今日发布调查报告，指控某中资镍矿企业在苏拉威西岛"
        "的冶炼厂未经处理直接向河流排放工业废水，导致下游20公里范围内"
        "水源重金属严重超标。当地村民表示近三个月已有大量鱼类死亡，"
        "部分村民出现皮肤溃烂症状。该企业回应称正在自查，但环保组织"
        "认为其态度消极。印尼环境部已介入调查。"
    )

    print(f"\n📝 中文负面（环保风险）:")
    print(f"  {text_zh[:60]}...")
    result = agent.analyze(text_zh)

    print(f"\n📊 分析结果:")
    print(f"  情感:     {result['sentiment_label']} (得分: {result['sentiment_score']})")
    print(f"  风险:     {result['risk_level']} / 类型: {result['risk_type']}")
    print(f"  实体:     {[e['name'] for e in result.get('entities', [])]}")
    print(f"  摘要:     {result['summary']}")

    if result.get("similar_cases"):
        print(f"  相似案例: {len(result['similar_cases'])} 个")
        for c in result["similar_cases"]:
            print(f"    - [{c['risk_level']}] {c['title'][:40]} (得分: {c['score']:.2f})")

    # 英文文本
    text_en = (
        "Chinese electric vehicle maker BYD announced plans to build a new "
        "manufacturing facility in Hungary, with an investment of approximately "
        "500 million euros. The factory is expected to create 3,000 local jobs. "
        "Hungarian Minister of Foreign Affairs welcomed the investment."
    )

    print(f"\n📝 英文正面:")
    print(f"  {text_en[:60]}...")
    result2 = agent.analyze(text_en, lang="en")

    print(f"\n📊 分析结果:")
    print(f"  情感:     {result2['sentiment_label']} (得分: {result2['sentiment_score']})")
    print(f"  风险:     {result2['risk_level']} / 类型: {result2['risk_type']}")
    print(f"  摘要:     {result2['summary']}")

    return agent


# ═══════════════════════════════════════════════════════════
# 测试2: RAG 知识库
# ═══════════════════════════════════════════════════════════

def test_knowledge_base():
    print_sep("测试2: RAG 知识库相似案例检索")

    from model.knowledge_base import KnowledgeBase
    kb = KnowledgeBase()
    kb.initialize()
    info = kb.get_info()

    print(f"  知识库: {'可用' if info['available'] else '不可用'}")
    print(f"  案例数: {info['case_count']}")

    if not info['available']:
        print("  ⚠️  知识库不可用，跳过检索测试")
        return

    queries = [
        ("中文", "工厂污染导致当地居民抗议"),
        ("英文", "labor strike protest working conditions"),
        ("跨语言", "government investigation Chinese company"),
    ]

    for lang, q in queries:
        print(f"\n  [{lang}] 检索: \"{q}\"")
        results = kb.search_similar(q, top_k=3)
        for r in results:
            print(f"    [{r['risk_level']:>6}] {r['score']:.4f} | {r['title'][:50]}")


# ═══════════════════════════════════════════════════════════
# 测试3: tweets.db 批量分析 + 准确率验证
# ═══════════════════════════════════════════════════════════

def test_batch_analysis(agent):
    print_sep("测试3: tweets.db 批量分析")

    from db.crud import get_opinions

    # 从 tweets.db 取数据
    print("\n  从 tweets.db 读取数据...")
    items, total = get_opinions(page=1, page_size=20)
    print(f"  数据库总条数: {total}")
    print(f"  本次测试取: {len(items)} 条")

    if not items:
        print("  ⚠️  无数据，跳过批量测试")
        return

    # 选取前5条做演示分析
    test_items = items[:5]

    for item in test_items:
        print(f"\n  ── ID={item.id} ──")
        print(f"  原文: {item.text[:80]}...")
        print(f"  已有标签: {item.sentiment_label} | 风险: {item.risk_level}")

        # 分析
        result = agent.analyze(item.text)

        print(f"  AI分析: {result['sentiment_label']} (得分:{result['sentiment_score']}) | "
              f"风险: {result['risk_level']}")

        # 对比
        match = "✅" if result['sentiment_label'] == item.sentiment_label else "⚠️"
        print(f"  对比: {match} 预测={result['sentiment_label']} vs 真实={item.sentiment_label}")


# ═══════════════════════════════════════════════════════════
# 测试4: 批量准确率统计
# ═══════════════════════════════════════════════════════════

def test_accuracy(agent):
    print_sep("测试4: 情感分析准确率统计")

    from db.crud import get_opinions

    # 取更多数据做统计
    items, total = get_opinions(page=1, page_size=50)
    print(f"  从 {total} 条中取 50 条验证准确率...")

    correct = 0
    total_checked = 0
    detail = {"positive": {"ok": 0, "total": 0},
              "negative": {"ok": 0, "total": 0},
              "neutral": {"ok": 0, "total": 0}}

    for item in items[:50]:
        if not item.sentiment_label:
            continue

        result = agent.analyze(item.text)
        predicted = result["sentiment_label"]
        actual = item.sentiment_label

        total_checked += 1
        detail[actual]["total"] += 1

        if predicted == actual:
            correct += 1
            detail[actual]["ok"] += 1

    if total_checked == 0:
        print("  ⚠️  无已标注数据可验证")
        return

    print(f"\n  验证 {total_checked} 条:")
    print(f"  总体准确率: {correct}/{total_checked} = {correct/total_checked*100:.1f}%")
    print()
    for label, data in detail.items():
        if data["total"] > 0:
            acc = data["ok"] / data["total"] * 100
            print(f"  {label:>8}: {data['ok']}/{data['total']} = {acc:.1f}%")


# ═══════════════════════════════════════════════════════════
# 主流程
# ═══════════════════════════════════════════════════════════

def main():
    print()
    print("╔══════════════════════════════════════════════════════╗")
    print("║       🧪 今日成果完整测试                            ║")
    print("║   AnalyzerAgent + RAG 知识库 + tweets.db            ║")
    print("╚══════════════════════════════════════════════════════╝")
    print(f"  时间: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"  数据库: data/tweets.db")
    print(f"  DeepSeek Key: {'已配置' if os.getenv('DEEPSEEK_API_KEY') else '未配置'}")

    # 检查 API Key
    if not os.getenv("DEEPSEEK_API_KEY"):
        print("\n  ⚠️  请先在 .env 中配置 DEEPSEEK_API_KEY")
        return

    try:
        # 测试1: 单条分析
        agent = test_single_analysis()

        # 测试2: 知识库
        test_knowledge_base()

        # 测试3: 批量分析
        test_batch_analysis(agent)

        # 测试4: 准确率
        test_accuracy(agent)

    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return

    print(f"\n{'='*60}")
    print("  ✅ 全部测试完成")
    print(f"{'='*60}")
    print()
    print("  测试总结:")
    print("  📌 AnalyzerAgent 单条分析 —— 验证情感/风险/实体/摘要输出")
    print("  📌 RAG 知识库检索     —— 验证相似案例检索效果")
    print("  📌 tweets.db 批量分析  —— 验证数据库对接 + 准确率")
    print()
    print("  后续步骤:")
    print("  1. python agent/examples/07_test_today.py  → 跑完整测试")
    print("  2. 开发 AlertAgent → agent/alerter.py")
    print("  3. 接入 D 的实际数据管道")


if __name__ == "__main__":
    main()
