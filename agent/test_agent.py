#!/usr/bin/env python3
"""
==============================
   LangChain 经典框架
   多功能 Agent 开发框架
==============================

使用方式:

  # 最简单的 Agent
  python main.py

  # 运行示例
  python examples/01_simple_chat.py
  python examples/02_react_agent.py
  python examples/03_web_search_agent.py
  python examples/04_rag_agent.py
  python examples/05_multi_agent.py

  # 交互模式
  python main.py --interactive

快速开始:
  1. 复制 .env.example 为 .env
  2. 填入你的 API Key
  3. pip install -r requirements.txt
  4. python main.py
"""

import sys
import os

# Windows 下强制 UTF-8 输出
try:
    sys.stdout.reconfigure(encoding="utf-8")   # type: ignore[attr-defined]
except Exception:
    pass

# 确保项目根目录在 path 中
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()

from agent import create_agent, quick_agent, create_llm, get_default_llm
from agent import ReActAgent, ConversationalAgent, StructuredOutputAgent, RAGAgent
from agent.tools import (
    ALL_TOOLS, WEB_TOOLS, FILE_TOOLS, CODE_TOOLS, DATA_TOOLS,
    web_search, web_fetch, wikipedia_search,
    read_file, write_file, list_files,
    python_repl, calculator,
    get_current_time, text_stats,
)
from agent.memory import ConversationMemory, VectorMemory
from utils import check_env, check_dependencies


def print_banner():
    print("""
╔══════════════════════════════════════════════════════╗
║                                                      ║
║      🦜🔗  LangChain 经典框架 v1.0                    ║
║                                                      ║
║      支持: ReAct | 对话 | 结构化 | RAG | 多Agent        ║
║      工具: 搜索 | 文件 | 代码 | 数据 | 日期               ║
║      记忆: 对话记忆 | 向量记忆 | 摘要记忆                  ║
║                                                      ║
╚══════════════════════════════════════════════════════╝
""")


def run_demo():
    """运行快速演示"""
    print_banner()

    # 环境检查
    print("=" * 50)
    print("  环境检查")
    print("=" * 50)
    env = check_env()
    for prov, info in env.items():
        status = "✅ 已配置" if info["configured"] else "⚠️ 未配置"
        print(f"  {prov}: {status} | 模型: {info['model']}")

    deps = check_dependencies()
    print("\n  依赖检查:")
    for name, status in deps.items():
        print(f"  {name}: {status}")
    print()

    # 检查是否有 API Key
    if not any(info["configured"] for info in env.values()):
        print("⚠️  未检测到任何 API Key 配置！")
        print("请创建 .env 文件并配置至少一个 LLM Provider：")
        print("  - 复制 .env.example 为 .env")
        print("  - 填入 DEEPSEEK_API_KEY 或 OPENAI_API_KEY")
        print("  - 然后重新运行 python main.py")
        return

    # 简单演示
    print("=" * 50)
    print("  快速演示")
    print("=" * 50)

    try:
        agent = quick_agent(
            system_prompt="你是一个简洁的助手，每次回复不超过 100 字。",
            temperature=0.5,
        )

        questions = [
            "用一句话介绍你自己。",
            "什么是 LangChain？",
        ]

        for q in questions:
            print(f"\n👤 用户: {q}")
            print(f"🤖 助手: ", end="", flush=True)
            reply = agent.run(q)
            print(reply)

        print("\n✅ 演示完成！框架运行正常。")
        print("\n📖 更多示例请运行:")
        print("  python examples/01_simple_chat.py       # 简单对话")
        print("  python examples/02_react_agent.py       # ReAct Agent")
        print("  python examples/03_web_search_agent.py  # Web 搜索")
        print("  python examples/04_rag_agent.py         # 文档问答")
        print("  python examples/05_multi_agent.py       # 多 Agent 协作")

    except Exception as e:
        print(f"\n❌ 运行出错: {e}")
        print("请检查：")
        print("  1. .env 文件中的 API Key 是否正确")
        print("  2. 网络是否可以访问 API 端点")
        print("  3. 模型名称是否有效")


def run_interactive():
    """交互式对话模式"""
    print_banner()
    print("交互模式 — 输入消息与 Agent 对话")
    print("输入 /help 查看命令，输入 /quit 退出\n")

    agent = quick_agent(
        system_prompt="你是一个全能的 AI 助手，可以使用各种工具帮助用户。",
        tools=ALL_TOOLS,
        temperature=0.3,
    )

    print(f"🤖 Agent 已就绪 (工具: {len(ALL_TOOLS)} 个)\n")

    while True:
        try:
            user_input = input("👤 > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 再见！")
            break

        if not user_input:
            continue

        if user_input == "/quit" or user_input == "/exit":
            print("👋 再见！")
            break
        elif user_input == "/help":
            print("""
命令:
  /help   - 显示此帮助
  /quit   - 退出
  /tools  - 列出所有可用工具
  /reset  - 重置对话
  /env    - 查看环境配置
""")
            continue
        elif user_input == "/tools":
            print("\n可用工具:")
            for t in ALL_TOOLS:
                desc = (t.description or "").split("\n")[0][:80]
                print(f"  🔧 {t.name}: {desc}")
            print()
            continue
        elif user_input == "/env":
            env = check_env()
            for prov, info in env.items():
                print(f"  {prov}: {'✅' if info['configured'] else '❌'} {info['model']}")
            print()
            continue
        elif user_input == "/reset":
            agent = quick_agent(
                system_prompt="你是一个全能的 AI 助手。",
                tools=ALL_TOOLS,
                temperature=0.3,
            )
            print("✅ 对话已重置\n")
            continue

        print("🤖 ", end="", flush=True)
        try:
            reply = agent.run(user_input)
            print(reply)
        except Exception as e:
            print(f"❌ 错误: {e}")
        print()


def run_single_query(query: str):
    """执行单次查询"""
    agent = quick_agent(
        tools=ALL_TOOLS,
        temperature=0.3,
    )
    print(f"🤖 ", end="", flush=True)
    reply = agent.run(query)
    print(reply)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="LangChain 经典框架")
    parser.add_argument("-i", "--interactive", action="store_true",
                       help="交互式对话模式")
    parser.add_argument("-q", "--query", type=str,
                       help="执行单次查询")
    parser.add_argument("--demo", action="store_true",
                       help="运行快速演示")
    args = parser.parse_args()

    if args.interactive:
        run_interactive()
    elif args.query:
        run_single_query(args.query)
    else:
        run_demo()
