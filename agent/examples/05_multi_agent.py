"""
示例 5：多 Agent 协作 — 研究 → 翻译 → 总结
"""

import sys, os
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from agent import create_agent
from agent.tools.web_tools import web_search, wikipedia_search
from agent.chains.sequential_chain import SequentialChain
from agent.llm import get_default_llm


def main():
    print("=" * 50)
    print("  示例 5：多 Agent 协作流水线")
    print("=" * 50)
    print()

    llm = get_default_llm()

    # ── 流水线方式 ──
    print("【方式一】顺序流水线: 研究 → 翻译 → 总结\n")

    pipeline = SequentialChain(llm)
    pipeline.add_step(
        "你是一个研究员。请用中文对以下主题做一个简要的分析（200字以内）。"
    )
    pipeline.add_step(
        "请将以下中文内容翻译成英文，保持专业术语的准确性。"
    )
    pipeline.add_step(
        "请将以下英文内容提炼为 3 条关键要点，每条不超过 20 个单词，用英文输出。"
    )

    topic = "人工智能在医疗领域的应用"
    print(f"📋 研究主题: {topic}\n")

    result = pipeline.run(topic, verbose=True)
    print(f"\n✅ 最终输出:\n{result}")

    # ── 并行 Agent 方式 ──
    print("\n\n【方式二】并行 Agent: 多个 Agent 从不同角度分析\n")

    researcher = create_agent(
        agent_type="react",
        tools=[web_search, wikipedia_search],
        name="ResearchAgent",
        temperature=0.2,
    )
    researcher.set_system_prompt(
        "你是一个技术研究员。搜索并提供关于指定主题的最新信息和数据。使用中文。"
    )

    critic = create_agent(
        agent_type="react",
        name="CriticAgent",
        temperature=0.3,
    )
    critic.set_system_prompt(
        "你是一个分析评论员。请对给定主题提供批判性分析，指出机遇、挑战和风险。使用中文。"
    )

    # 研究
    print("🔍 研究员 Agent 工作中...")
    research_result = researcher.run(f"搜索: {topic}")
    print(f"研究员: {research_result[:300]}...\n")

    # 分析
    print("🎯 评论员 Agent 工作中...")
    critic_result = critic.run(
        f"请对以下研究报告进行分析评论:\n{research_result}"
    )
    print(f"评论员: {critic_result[:300]}...")


if __name__ == "__main__":
    main()
