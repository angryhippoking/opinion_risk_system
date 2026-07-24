#!/usr/bin/env python3
"""
示例 6：AnalyzerAgent + RAG 知识库 完整演示
===========================================

演示内容:
  1. 初始化 ChromaDB 持久化知识库（data/chroma/）
  2. 加载样本案例到知识库
  3. 使用 AnalyzerAgent 分析单条文本
  4. 批量分析多条文本
  5. 查看知识库检索到的相似案例

运行方式:
  python agent/examples/06_analyzer_demo.py

注意:
  - 首次运行会自动下载 sentence-transformers 模型（约 80MB）
  - 需要配置 .env 中的 API Key（至少一个 provider）
"""

import sys
import os

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# 确保项目根目录在 sys.path 中
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from dotenv import load_dotenv
load_dotenv()


def print_sep(title: str):
    print()
    print("=" * 60)
    print(f"  {title}")
    print("=" * 60)


# ═══════════════════════════════════════════════════════════
# 1. 初始化知识库
# ═══════════════════════════════════════════════════════════

def demo_knowledge_base():
    """演示知识库初始化和检索"""
    print_sep("步骤 1：初始化 RAG 知识库")

    from model.knowledge_base import KnowledgeBase

    kb = KnowledgeBase()
    kb.initialize()

    info = kb.get_info()
    print(f"  知识库状态: {'✅ 可用' if info['available'] else '❌ 不可用'}")
    print(f"  存储位置: {info['persist_dir']}")
    print(f"  案例数: {info['case_count']}")

    if not info['available']:
        print("  ⚠️  知识库不可用，后续相似案例检索将跳过")
        return kb

    # 检索测试
    print("\n  检索测试 — 输入: '污染问题导致当地居民抗议'")
    results = kb.search_similar("污染问题导致当地居民抗议", top_k=3)

    if results:
        print(f"  找到 {len(results)} 个相似案例:")
        for i, r in enumerate(results, 1):
            print(f"  [{i}] [{r['risk_level']}] {r['title']}")
            print(f"      相似度: {r['score']}, 风险类型: {r['risk_type']}")
    else:
        print("  未找到相似案例")

    return kb


# ═══════════════════════════════════════════════════════════
# 2. AnalyzerAgent 单条分析
# ═══════════════════════════════════════════════════════════

def demo_analyze_single(kb=None):
    """演示单条文本分析"""
    print_sep("步骤 2：AnalyzerAgent 单条分析")

    from agent.analyzer import AnalyzerAgent

    # 创建 AnalyzerAgent（传知识库实例避免重复初始化）
    agent = AnalyzerAgent(
        use_knowledge_base=True,
        knowledge_base_top_k=3,
        temperature=0.1,
    )
    if kb:
        agent.set_knowledge_base(kb)

    # 测试文本 1：中文负面（环保）
    text1 = (
        "印尼环保组织今日发布调查报告，指控某中资镍矿企业在苏拉威西岛"
        "的冶炼厂未经处理直接向河流排放工业废水，导致下游20公里范围内"
        "水源重金属严重超标。当地村民表示近三个月已有大量鱼类死亡，"
        "部分村民出现皮肤溃烂症状。该企业回应称正在自查，但环保组织"
        "认为其态度消极。印尼环境部已介入调查。"
    )

    print(f"\n📝 输入文本 1 (环保风险):")
    print(f"   {text1[:80]}...")

    result1 = agent.analyze(text1)

    print(f"\n📊 分析结果 1:")
    print(f"  情感: {result1['sentiment_label']} (得分: {result1['sentiment_score']})")
    print(f"  风险: {result1['risk_level']} / 类型: {result1['risk_type']}")
    print(f"  实体: {json_dumps(result1.get('entities', []))}")
    print(f"  摘要: {result1['summary']}")

    if result1.get("similar_cases"):
        print(f"  相似案例 ({len(result1['similar_cases'])} 个):")
        for case in result1["similar_cases"]:
            print(f"    - [{case.get('risk_level','?')}] {case.get('title','')[:50]}")

    # 测试文本 2：英文中性
    text2 = (
        "Chinese electric vehicle maker BYD announced plans to build a new "
        "manufacturing facility in Hungary, with an investment of approximately "
        "€500 million. The factory is expected to create 3,000 local jobs and "
        "will serve the European market. Hungarian Minister of Foreign Affairs "
        "welcomed the investment, calling it a significant boost to the local economy."
    )

    print(f"\n📝 输入文本 2 (英文正面):")
    print(f"   {text2[:80]}...")

    result2 = agent.analyze(text2, lang="en")

    print(f"\n📊 分析结果 2:")
    print(f"  情感: {result2['sentiment_label']} (得分: {result2['sentiment_score']})")
    print(f"  风险: {result2['risk_level']} / 类型: {result2['risk_type']}")
    print(f"  实体: {json_dumps(result2.get('entities', []))}")
    print(f"  摘要: {result2['summary']}")

    return agent


# ═══════════════════════════════════════════════════════════
# 3. 批量分析
# ═══════════════════════════════════════════════════════════

def demo_batch_analysis(agent):
    """演示批量分析"""
    print_sep("步骤 3：批量分析")

    test_texts = [
        "产品质量堪忧，退货率高达30%，消费者集体投诉到消协。",
        "Rise of Chinese AI startups challenges Silicon Valley dominance in natural language processing sector.",
        "华为与沙特电信签署5.5G商用合同，助力中东数字化转型。",
    ]

    print(f"  待分析文本数: {len(test_texts)}")
    results = agent.analyze_batch(test_texts)

    for i, r in enumerate(results):
        print(f"\n  [{i + 1}] 情感={r['sentiment_label']} | "
              f"风险={r['risk_level']} | 类型={r['risk_type']}")
        print(f"      摘要: {r['summary'][:60]}")


# ═══════════════════════════════════════════════════════════
# 4. 检查 ChromaDB 持久化
# ═══════════════════════════════════════════════════════════

def demo_check_persistence():
    """验证 ChromaDB 持久化存储"""
    print_sep("步骤 4：验证持久化存储")

    from model.knowledge_base import KnowledgeBase

    # 重新创建实例（模拟重启），看数据是否还在
    kb2 = KnowledgeBase()
    kb2.initialize()

    info = kb2.get_info()
    print(f"  重启后案例数: {info['case_count']}")
    print(f"  持久化目录: {info['persist_dir']}")
    print(f"  💾 数据已持久化到磁盘，下次启动自动加载")

    return kb2


# ═══════════════════════════════════════════════════════════
# 辅助
# ═══════════════════════════════════════════════════════════

def json_dumps(obj) -> str:
    import json
    return json.dumps(obj, ensure_ascii=False)


# ═══════════════════════════════════════════════════════════
# 主流程
# ═══════════════════════════════════════════════════════════

def main():
    print()
    print("╔══════════════════════════════════════════════════════╗")
    print("║       🕵️  AnalyzerAgent + RAG 知识库               ║")
    print("║       舆情分析 — 全维度自动分析演示                  ║")
    print("╚══════════════════════════════════════════════════════╝")
    print()
    print("  项目: 企业出海舆情风险监测系统")
    print("  角色: C（模型与智能分析）")
    print(f"  时间: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print()

    # 检查 API Key
    from utils.helpers import check_env
    env = check_env()
    has_key = any(info["configured"] for info in env.values())
    if not has_key:
        print("  ⚠️ 未检测到 API Key!")
        print("  请在 .env 文件中配置至少一个 LLM Provider：")
        print("    DEEPSEEK_API_KEY=sk-xxx  (推荐)")
        print("    OPENAI_API_KEY=sk-xxx")
        print("  或在 .env 中设置 DEFAULT_PROVIDER=ollama 使用本地模型")
        print()
        print("  但知识库初始化不受影响，继续演示...\n")

    # 执行演示
    try:
        kb = demo_knowledge_base()
        agent = demo_analyze_single(kb)
        demo_batch_analysis(agent)
        demo_check_persistence()
    except Exception as e:
        print(f"\n❌ 演示出错: {e}")
        import traceback
        traceback.print_exc()
        return

    # 完成
    print()
    print("=" * 60)
    print("  ✅ 演示完成")
    print()
    print("  总结:")
    print("  📁 data/chroma/          — ChromaDB 向量知识库（已持久化）")
    print("  📄 agent/analyzer.py     — AnalyzerAgent（分析 Agent）")
    print("  📄 model/knowledge_base.py — 知识库管理器")
    print("  📄 model/embeddings.py   — Embedding 工厂")
    print("  📄 data/samples/historical_cases.json — 12 条样本案例")
    print()
    print("  下一步:")
    print("  1. 配置 API Key 后重新运行，体验 LLM 分析能力")
    print("  2. 部署运行: cd opinion_risk_system && python agent/examples/06_analyzer_demo.py")
    print("=" * 60)


if __name__ == "__main__":
    main()
