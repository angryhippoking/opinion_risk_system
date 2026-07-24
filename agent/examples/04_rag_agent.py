"""
示例 4：RAG Agent — 基于本地文档的问答
"""

import sys, os
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from agent import create_agent


def main():
    print("=" * 50)
    print("  示例 4：RAG Agent（文档问答）")
    print("=" * 50)
    print()

    # 准备示例文档
    data_dir = os.path.join(os.path.dirname(__file__), "..", "data")
    os.makedirs(data_dir, exist_ok=True)

    # 创建示例知识文件
    sample_doc = os.path.join(data_dir, "company_info.txt")
    with open(sample_doc, "w", encoding="utf-8") as f:
        f.write("""# 关于星辰科技

星辰科技有限公司成立于2020年，总部位于深圳。
公司专注于人工智能和大数据领域，核心产品包括：
1. 星辰AI平台 - 面向企业的AI开发平台
2. 星图数据分析系统 - 实时大数据分析引擎
3. 星辰云脑 - 云端模型训练服务

团队成员超过200人，其中研发人员占比70%以上。
公司于2023年完成B轮融资，金额3亿元人民币。
2024年营收突破2亿元，服务客户超过500家企业。

CEO张伟毕业于清华大学计算机系，拥有15年AI行业经验。
CTO李娜是前Google Brain研究员，在自然语言处理领域有深入造诣。

公司文化：创新、协作、用户至上。
地址：深圳市南山区科技园南路88号星辰大厦15-18层
联系电话：0755-8888-6666
联系邮箱：contact@xingchen-tech.com
""")

    # 创建 RAG Agent
    agent = create_agent(
        agent_type="rag",
        temperature=0.1,
    )

    # 加载文档
    print(f"📄 加载文档: {sample_doc}")
    count = agent.load_documents(data_dir)
    print(f"✅ 已加载 {count} 个文档块\n")

    queries = [
        "星辰科技的核心产品有哪些？",
        "公司CEO是谁？有什么背景？",
        "公司的融资情况和营收是多少？",
        "怎么联系星辰科技？",
    ]

    for q in queries:
        print(f"👤 用户: {q}")
        reply = agent.query(q)
        print(f"🤖 助手: {reply}")
        print("-" * 40)

    # 查看知识库信息
    info = agent.get_store_info()
    print(f"\n📊 知识库状态: {info}")


if __name__ == "__main__":
    main()
