"""
示例 2：ReAct Agent — 使用工具解决问题
"""

import sys, os
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from agent import create_agent
from agent.tools import calculator, get_current_time, date_diff, text_stats


def main():
    print("=" * 50)
    print("  示例 2：ReAct Agent（带工具）")
    print("=" * 50)
    print()

    # 创建 ReAct Agent，配工具
    agent = create_agent(
        agent_type="react",
        tools=[calculator, get_current_time, date_diff, text_stats],
        temperature=0.1,
    )

    queries = [
        "现在是什么时间？请告诉我今天的日期和星期几。",
        "计算 (15 * 37 + 280) / 5 的结果。",
        "从 2026-01-01 到今天过了多少天？",
    ]

    for q in queries:
        print(f"\n👤 用户: {q}")
        print(f"🤖 助手: ", end="", flush=True)
        reply = agent.run(q)
        print(reply)
        print("-" * 40)


if __name__ == "__main__":
    main()
