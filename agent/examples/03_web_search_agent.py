"""
示例 3：Web 搜索 Agent — 联网搜索获取最新信息
"""

import sys, os
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from agent import create_agent
from agent.tools.web_tools import web_search, web_fetch, wikipedia_search


def main():
    print("=" * 50)
    print("  示例 3：Web 搜索 Agent")
    print("=" * 50)
    print()

    agent = create_agent(
        agent_type="react",
        tools=[web_search, web_fetch, wikipedia_search],
        temperature=0.2,
    )

    queries = [
        "2024年诺贝尔物理学奖颁给了谁？他们的主要贡献是什么？",
        "帮我查一下 Python 3.13 有哪些重要的新特性。",
        "现在的比特币价格大概多少美元？最近有什么大新闻？",
    ]

    for q in queries:
        print(f"\n👤 用户: {q}")
        print(f"🤖 助手: ", end="", flush=True)
        reply = agent.run(q)
        print(reply)
        print("-" * 40)


if __name__ == "__main__":
    main()
