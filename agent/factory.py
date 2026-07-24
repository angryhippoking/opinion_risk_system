"""
Agent 工厂 — 统一创建各种类型的 Agent
"""

from typing import Optional, Literal

from langchain_core.language_models import BaseChatModel

from .base import BaseAgent
from .react import ReActAgent
from .conversational import ConversationalAgent
from .structured import StructuredOutputAgent
from .rag import RAGAgent


AgentType = Literal["react", "conversational", "structured", "rag", "custom"]


def create_agent(
    agent_type: AgentType = "react",
    llm: Optional[BaseChatModel] = None,
    system_prompt: Optional[str] = None,
    tools: Optional[list] = None,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    recursion_limit: int = 25,
    name: Optional[str] = None,
    **kwargs,
) -> BaseAgent:
    """
    统一 Agent 工厂。

    参数:
        agent_type: Agent 类型
            - "react": ReAct Agent（推理+行动循环）
            - "conversational": 对话 Agent（带记忆）
            - "structured": 结构化输出 Agent
            - "rag": RAG Agent（检索增强生成）
            - "custom": 自定义 Agent（需传入 system_prompt 和 tools）
        llm: LLM 实例
        system_prompt: 系统提示词（覆盖默认）
        tools: 工具列表
        provider: LLM 提供商
        model: 模型名称
        temperature: 温度参数
        recursion_limit: 最大工具调用轮数
        name: Agent 名称
        **kwargs: 其他参数（如 rag 的 vector_store）

    返回:
        BaseAgent 实例

    使用示例:
        # 最简单的 ReAct Agent
        agent = create_agent("react")

        # 带工具的 ReAct Agent
        from tools.web_tools import web_search
        agent = create_agent("react", tools=[web_search])

        # RAG Agent
        agent = create_agent("rag", vector_store=my_store)

        # 对话 Agent
        agent = create_agent("conversational", temperature=0.7)
    """
    common = dict(
        llm=llm,
        provider=provider,
        model=model,
        temperature=temperature,
        recursion_limit=recursion_limit,
        name=name,
    )

    if agent_type == "react":
        agent = ReActAgent(**common)
        if tools:
            agent.add_tools(tools)
        if system_prompt:
            agent.set_system_prompt(system_prompt)
        return agent

    elif agent_type == "conversational":
        agent = ConversationalAgent(**common)
        if tools:
            agent.add_tools(tools)
        if system_prompt:
            agent.set_system_prompt(system_prompt)
        return agent

    elif agent_type == "structured":
        output_schema = kwargs.pop("output_schema", None)
        agent = StructuredOutputAgent(output_schema=output_schema, **common)
        if system_prompt:
            agent.set_system_prompt(system_prompt)
        return agent

    elif agent_type == "rag":
        vector_store = kwargs.pop("vector_store", None)
        agent = RAGAgent(vector_store=vector_store, **common)
        if system_prompt:
            agent.set_system_prompt(system_prompt)
        return agent

    elif agent_type == "custom":
        # 创建自定义 Agent — 必须在实例化前清除抽象方法标记
        CustomAgent = type("CustomAgent", (BaseAgent,), {})
        CustomAgent.__abstractmethods__ = frozenset()
        agent = CustomAgent(**common)
        # 通过内部属性设置
        agent._custom_system_prompt = system_prompt or "你是一个有用的 AI 助手。"
        agent._custom_tools = tools or []

        # 重写 property（类级别，后续实例生效）
        CustomAgent.system_prompt = property(lambda self: self._custom_system_prompt)
        CustomAgent.tools = property(lambda self: self._custom_tools)

        # 添加设置方法
        def set_sp(prompt):
            agent._custom_system_prompt = prompt
            agent._built = False
        def add_t(tools_list):
            agent._custom_tools.extend(tools_list)
            agent._built = False
        agent.set_system_prompt = set_sp
        agent.add_tools = add_t

        return agent

    else:
        raise ValueError(f"未知的 Agent 类型: {agent_type}，可选: react, conversational, structured, rag, custom")


# ═══════════════════════════════════════════════════════════
# 快捷函数
# ═══════════════════════════════════════════════════════════

def quick_agent(
    system_prompt: str = "你是一个有用的 AI 助手。",
    tools: Optional[list] = None,
    model: Optional[str] = None,
    temperature: float = 0.3,
) -> BaseAgent:
    """最快捷地创建一个 Agent"""
    return create_agent(
        agent_type="custom",
        system_prompt=system_prompt,
        tools=tools or [],
        model=model,
        temperature=temperature,
    )
