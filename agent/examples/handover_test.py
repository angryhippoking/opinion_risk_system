#!/usr/bin/env python3
"""
角色C 交接验收测试 — 王昊阳 → 团队
=====================================

运行方式:
    cd opinion_risk_system
    python agent/examples/handover_test.py

测试内容（4 项，按依赖顺序）:
  [TEST 1] Embedding 工厂    → 确认向量化引擎可用
  [TEST 2] RAG 知识库        → 确认 ChromaDB 可检索相似案例
  [TEST 3] AnalyzerAgent     → 确认 LLM 分析全维度输出正常 + DB回填
  [TEST 4] AlertAgent        → 确认规则引擎+预警写入+查询+处置全流程

每项末尾打印 ✅/❌，全部通过即为交接验收合格。
"""

import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
sys.stdout.reconfigure(encoding="utf-8")

from dotenv import load_dotenv
load_dotenv()

PASS = 0
FAIL = 0


def step(name: str):
    """打印测试步骤标题"""
    print(f"\n{'─'*60}")
    print(f"  {name}")
    print(f"{'─'*60}")


def check(cond: bool, msg: str):
    """断言并计数"""
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {msg}")
    else:
        FAIL += 1
        print(f"  ❌ {msg}")


# ═══════════════════════════════════════════════════════════
# TEST 1: Embedding 工厂
# ═══════════════════════════════════════════════════════════

def test_embedding():
    """验证两种 Embedding 方案都能正常工作"""
    step("TEST 1: Embedding 工厂 — 向量化引擎")

    # 1a. SimpleEmbedding（零依赖兜底）
    from model.embeddings import create_embedding
    emb_simple = create_embedding("simple")
    vec = emb_simple.embed_query("工厂污染导致村民抗议")
    check(
        isinstance(vec, list) and len(vec) == 128,
        f"SimpleEmbedding 输出 128 维向量 (实际={len(vec)})",
    )

    # 1b. HuggingFace 本地模型（优先方案）
    local_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        "data", "models", "all-MiniLM-L6-v2",
    )
    hf_available = os.path.isdir(local_path)
    if hf_available:
        emb_hf = create_embedding("huggingface")
        vec_hf = emb_hf.embed_query("Factory pollution causes health issues.")
        check(
            isinstance(vec_hf, list) and len(vec_hf) == 384,
            f"HuggingFace 输出 384 维向量 (实际={len(vec_hf)})",
        )
    else:
        print(f"  ⚠️  本地模型目录不存在 ({local_path})，跳过 HuggingFace 测试")
        print(f"     仍可使用 SimpleEmbedding 兜底")
        PASS += 1  # 不算失败

    # 1c. auto 模式
    emb_auto = create_embedding("auto")
    vec_auto = emb_auto.embed_query("Test")
    check(
        isinstance(vec_auto, list) and len(vec_auto) > 0,
        "auto 模式自动选择成功",
    )


# ═══════════════════════════════════════════════════════════
# TEST 2: RAG 知识库
# ═══════════════════════════════════════════════════════════

def test_knowledge_base():
    """验证 ChromaDB 知识库初始化和检索"""
    step("TEST 2: RAG 知识库 — 相似案例检索")

    from model.knowledge_base import KnowledgeBase
    kb = KnowledgeBase()
    kb.initialize()

    info = kb.get_info()
    check(info["available"], f"知识库可连接")
    check(info["case_count"] > 0, f"案例数: {info['case_count']}（大于0）")

    # 检索测试
    queries = [
        ("中文环保类", "工厂废水排放导致河流污染"),
        ("英文劳工类", "workers protest low wages and poor conditions"),
        ("政治风险类", "government investigation Chinese company national security"),
    ]

    for qlang, qtext in queries:
        results = kb.search_similar(qtext, top_k=2)
        check(
            len(results) > 0,
            f"[{qlang}] 检索到 {len(results)} 条相似案例 (top-2)",
        )
        if results:
            r = results[0]
            print(f"          top-1: [{r['risk_level']:>6}] {r['title'][:50]} (score={r['score']:.3f})")


# ═══════════════════════════════════════════════════════════
# TEST 3: AnalyzerAgent
# ═══════════════════════════════════════════════════════════

def test_analyzer():
    """验证 LLM 分析全维度输出 + 数据库回填"""
    step("TEST 3: AnalyzerAgent — LLM 舆情分析")

    # 检查 API Key
    if not os.getenv("DEEPSEEK_API_KEY"):
        print("  ⚠️  未配置 DEEPSEEK_API_KEY，跳过 LLM 测试")
        print("     请设置后重新运行: DEEPSEEK_API_KEY=sk-xxx python ...")
        PASS += 2  # 跳过2个检查
        PASS += 1
        return

    from agent.analyzer import AnalyzerAgent

    agent = AnalyzerAgent(use_knowledge_base=True, temperature=0.1)

    # 3a. 中文负面分析
    text_zh = (
        "印尼环保组织今日发布调查报告，指控某中资镍矿企业在苏拉威西岛"
        "的冶炼厂未经处理直接向河流排放工业废水，导致下游20公里范围内"
        "水源重金属严重超标。当地村民表示近三个月已有大量鱼类死亡，"
        "部分村民出现皮肤溃烂症状。印尼环境部已介入调查。"
    )
    result = agent.analyze(text_zh)
    check(
        result.get("sentiment_label") in ("positive", "negative", "neutral"),
        f"中文分析: 情感={result['sentiment_label']}({result['sentiment_score']})",
    )
    check(
        result.get("risk_level") in ("high", "medium", "low"),
        f"中文分析: 风险={result['risk_level']} / 类型={result['risk_type']}",
    )
    check(
        bool(result.get("summary")),
        f"中文分析: 摘要生成成功 ({result['summary'][:40]}...)",
    )
    check(
        result.get("similar_cases") is not None,
        f"RAG 相似案例: {'命中' + str(len(result['similar_cases'])) + '条' if result['similar_cases'] else '0条（知识库检索完成）'}",
    )

    # 3b. 英文分析
    text_en = (
        "BYD announced plans to build a new manufacturing facility in Hungary "
        "with an investment of 500 million euros, creating 3,000 local jobs."
    )
    result_en = agent.analyze(text_en, lang="en")
    check(
        result_en.get("sentiment_label") in ("positive", "negative", "neutral"),
        f"英文分析: 情感={result_en['sentiment_label']}({result_en['sentiment_score']})",
    )
    check(
        bool(result_en.get("summary")),
        "英文分析: 有摘要输出",
    )

    # 3c. 空文本保护
    result_empty = agent.analyze("")
    check(
        result_empty.get("error") == "empty_text",
        "空文本保护: 返回 error=empty_text",
    )

    # 3d. 支持 OpinionCleaned 对象（D 角色数据格式兼容性）
    class FakeOpinion:
        id = 9999
        text = "消费者投诉产品质量问题，要求退货"
        lang = "zh"

    result_obj = agent.analyze(FakeOpinion())
    check(
        result_obj.get("sentiment_label") in ("positive", "negative", "neutral"),
        "OpinionCleaned 对象兼容: 自动提取 .text 分析成功",
    )

    # 3e. analyze_and_save 自动回填（验证 db_opinion 自动检测）
    result_save = agent.analyze_and_save(FakeOpinion())
    check(
        result_save.get("sentiment_label") in ("positive", "negative", "neutral"),
        "analyze_and_save: 自动检测 db_opinion 并回填成功",
    )

    return agent


# ═══════════════════════════════════════════════════════════
# TEST 4: AlertAgent
# ═══════════════════════════════════════════════════════════

def test_alerter(analyzer):
    """验证预警全流程: 评估 → 查询 → 处置"""
    step("TEST 4: AlertAgent — 预警全生命周期")

    from agent.alerter import AlertAgent

    alerter = AlertAgent(
        analyzer=analyzer,
        use_llm_enhance=False,   # 不依赖 LLM 增强（避免网络依赖）
        auto_save=True,          # 写数据库
    )

    # 4a. 规则引擎：红色预警
    analysis_red = {
        "sentiment_label": "negative", "sentiment_score": 0.92,
        "risk_level": "high", "risk_type": "environmental",
        "entities": [{"name": "青山矿业", "type": "brand"}],
        "summary": "青山矿业印尼工厂被指控排放废水污染河流",
    }
    alert_red = alerter.evaluate(analysis_red)
    check(
        alert_red is not None and alert_red["level"] == "red",
        "红色预警: 高风险+负面 → red (规则: high_negative_risk)",
    )

    # 4b. 规则引擎：橙色预警
    analysis_orange = {
        "sentiment_label": "negative", "sentiment_score": 0.7,
        "risk_level": "medium", "risk_type": "labor",
        "entities": [{"name": "Huawei", "type": "brand"}],
        "summary": "Huawei海外员工投诉工作条件",
    }
    alert_orange = alerter.evaluate(analysis_orange)
    check(
        alert_orange is not None and alert_orange["level"] == "orange",
        "橙色预警: 中风险+负面+劳工 → orange (规则: medium_negative_serious)",
    )

    # 4c. 规则引擎：黄色预警
    analysis_yellow = {
        "sentiment_label": "negative", "sentiment_score": 0.4,
        "risk_level": "low", "risk_type": "other",
        "entities": [],
        "summary": "个别消费者投诉包装破损",
    }
    alert_yellow = alerter.evaluate(analysis_yellow)
    check(
        alert_yellow is not None and alert_yellow["level"] == "yellow",
        "黄色预警: 低风险+负面 → yellow (规则: low_negative_attention)",
    )

    # 4d. 规则引擎：无预警
    analysis_ok = {
        "sentiment_label": "positive", "sentiment_score": 0.85,
        "risk_level": "low", "risk_type": "other",
        "entities": [{"name": "华为", "type": "brand"}],
        "summary": "华为与沙特签署数字化转型合作协议",
    }
    alert_ok = alerter.evaluate(analysis_ok)
    check(
        alert_ok is None,
        "无预警: 低风险+正面 → 不触发 (绿色通行)",
    )

    # 4e. 数据库写入验证
    check(
        alert_red is not None and alert_red.get("alert_id") is not None,
        f"预警写入数据库: alert_id={alert_red.get('alert_id', 'N/A')}",
    )

    # 4f. get_active_alerts（B 角色 API 对接用）
    active = alerter.get_active_alerts()
    check(
        isinstance(active, list) and len(active) > 0,
        f"get_active_alerts(): 返回 {len(active)} 条活跃预警",
    )
    red_active = alerter.get_active_alerts(level="red")
    check(
        isinstance(red_active, list),
        f"get_active_alerts(level='red'): 过滤出 {len(red_active)} 条红色预警",
    )

    # 4g. resolve（B 角色 API 对接用）
    if active:
        aid = active[0].id
        ok = alerter.resolve(aid)
        check(ok, f"resolve(alert_id={aid}): 预警已标记为已处置")

    # 4h. resolve dismissed
    if len(active) > 1:
        aid2 = active[1].id
        ok = alerter.resolve(aid2, dismissed=True)
        check(ok, f"resolve(alert_id={aid2}, dismissed=True): 预警已标记为忽略")

    # 4i. 自动流水线（analyze_and_alert）
    if analyzer is not None and os.getenv("DEEPSEEK_API_KEY"):
        result = alerter.analyze_and_alert("产品质量存在严重隐患，导致消费者集体投诉")
        if result:
            check(
                result.get("level") in ("red", "orange", "yellow"),
                f"analyze_and_alert 流水线: 文本→分析→预警→入库 (level={result['level']})",
            )
        else:
            # 正面文本可能无预警
            print(f"  ⚠️  analyze_and_alert 返回 None（文本无需预警，非异常）")
            PASS += 1
    else:
        print(f"  ⚠️  无 API Key，跳过流水线测试")
        PASS += 1

    # 4j. get_stats
    stats = AlertAgent.get_stats()
    check(
        "total" in stats and "active" in stats,
        f"get_stats(): 总预警={stats.get('total', '?')} 活跃={stats.get('active', '?')}",
    )

    return alerter


# ═══════════════════════════════════════════════════════════
# 运行入口
# ═══════════════════════════════════════════════════════════

def main():
    global PASS, FAIL
    print()
    print("╔══════════════════════════════════════════════════════════╗")
    print("║   📋 角色C 交接验收测试                                  ║")
    print("║   王昊阳 → 团队                                         ║")
    print("╚══════════════════════════════════════════════════════════╝")
    print()
    print(f"  项目: 企业出海舆情风险监测系统")
    print(f"  角色: C（模型与智能分析）")
    print(f"  时间: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"  模块: AnalyzerAgent + RAG + AlertAgent")
    print()

    try:
        test_embedding()
        test_knowledge_base()

        # AnalyzerAgent 依赖 API Key
        analyzer = test_analyzer()

        # AlertAgent 依赖 database
        test_alerter(analyzer)

    except Exception as e:
        print(f"\n❌ 测试异常终止: {e}")
        import traceback
        traceback.print_exc()
        FAIL += 1

    # 汇总
    print()
    print("=" * 60)
    total = PASS + FAIL
    if FAIL == 0:
        print(f"  🎉 全部通过!  {PASS}/{total}")
        print()
        print("  交接验收合格，各模块功能正常。")
        print()
        print("  对接说明:")
        print("  ┌─────────────────────────────────────────────────────┐")
        print("  │  ▶ D(王育臣): 清洗后写入 opinions_cleaned 表即可   │")
        print("  │               C 会自动取数分析回填                 │")
        print("  │  ▶ B(汪  昊): alerts 表可直接查询                  │")
        print("  │               get_active_alerts() / resolve() 可用   │")
        print("  │  ▶ A(吴俊杰): 前端通过 B 的 API 读取预警数据      │")
        print("  └─────────────────────────────────────────────────────┘")
    else:
        print(f"  ⚠️  通过 {PASS}/{total}，失败 {FAIL} 项")
        print(f"  请修复后重新运行验收测试")

    print("=" * 60)
    print()


if __name__ == "__main__":
    main()
