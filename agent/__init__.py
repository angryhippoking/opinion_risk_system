"""
舆情风险监测 — LangChain Agent 模块
====================================

提供:
  - 多种 Agent 类型: ReAct, Conversational, Structured, RAG
  - 丰富的内置工具: 搜索, 文件, 代码, 数据
  - 灵活的 LLM 支持: OpenAI, DeepSeek, 本地模型
  - 记忆管理: 对话记忆, 向量记忆, 摘要记忆
  - 检索增强: 文档加载, 向量化, RAG 问答
  - 流式输出: 实时 token 流, 工具调用监控

快速开始:
  from agent import create_agent, quick_agent

  agent = quick_agent("你是一个助手")
  reply = agent.run("你好")
"""

from .base import BaseAgent
from .llm import create_llm, get_default_llm, get_fast_llm, get_creative_llm
from .factory import create_agent, quick_agent
from .react import ReActAgent
from .conversational import ConversationalAgent
from .structured import StructuredOutputAgent
from .rag import RAGAgent

__all__ = [
    "BaseAgent",
    "create_llm",
    "get_default_llm",
    "get_fast_llm",
    "get_creative_llm",
    "create_agent",
    "quick_agent",
    "ReActAgent",
    "ConversationalAgent",
    "StructuredOutputAgent",
    "RAGAgent",
]
