"""
示例 1：最简单的对话 Agent
"""

import sys, os
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from agent import quick_agent


def main():
    print("=" * 50)
    print("  示例 1：简单对话 Agent")
    print("=" * 50)
    print()

    # 创建 Agent（3 行代码）
    agent = quick_agent(
        system_prompt="你是一个友好的中文助手，回复简洁有力。",
        temperature=0.7,
    )

    # 对话
    questions = [
        "用一句话介绍你自己。",
        "什么是 LangChain？用不超过 50 个字解释。",
        "推荐 3 个学习 Python 的资源。",
    ]

    for q in questions:
        print(f"\n👤 用户: {q}")
        print(f"🤖 助手: ", end="", flush=True)
        reply = agent.run(q)
        print(reply)
        print("-" * 40)


if __name__ == "__main__":
    main()
