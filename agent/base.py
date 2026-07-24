"""
基础 Agent 类 — 所有 Agent 的基类
提供消息处理、工具调用、错误恢复等通用功能
"""

import uuid
from abc import ABC, abstractmethod
from typing import Optional, Any, Callable

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage, HumanMessage, SystemMessage, ToolMessage,
    BaseMessage,
)
from langchain_core.tools import BaseTool
from langchain.agents import create_agent

from .llm import create_llm, _patch_tool_call_id
from utils.logger import get_logger


class BaseAgent(ABC):
    """
    所有 Agent 的抽象基类。

    使用方式:
        class MyAgent(BaseAgent):
            @property
            def system_prompt(self) -> str:
                return "你是一个有用的助手"

            @property
            def tools(self) -> list:
                return [my_tool_1, my_tool_2]

        agent = MyAgent()
        result = agent.run("你好")
    """

    def __init__(
        self,
        llm: Optional[BaseChatModel] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        recursion_limit: int = 25,
        name: Optional[str] = None,
        **llm_kwargs,
    ):
        """
        参数:
            llm: 直接传入 LLM 实例（优先级最高）
            provider: LLM 提供商名称
            model: 模型名称
            temperature: 温度参数
            recursion_limit: 最大工具调用轮数
            name: Agent 名称（用于日志）
            **llm_kwargs: 传递给 create_llm 的其他参数
        """
        self.name = name or self.__class__.__name__
        self.logger = get_logger(self.name)
        self.recursion_limit = recursion_limit

        # LLM
        if llm is not None:
            self._llm = llm
        else:
            self._llm = create_llm(
                provider=provider,
                model=model,
                temperature=temperature,
                **llm_kwargs,
            )

        # 确保兼容性
        _patch_tool_call_id()

        # 内部状态
        self._agent = None
        self._built = False
        self._callbacks: list[Callable] = []

    # ── 子类需实现的属性 ──────────────────────────────────

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """系统提示词"""
        ...

    @property
    def tools(self) -> list:
        """工具列表（子类可重写）"""
        return []

    @property
    def extra_llm_kwargs(self) -> dict:
        """额外的 LLM 参数"""
        return {}

    # ── Agent 构建 ────────────────────────────────────────

    def build(self) -> Any:
        """构建 LangChain Agent（可重写以自定义构建逻辑）"""
        if self._built:
            return self._agent

        agent_kwargs = {
            "model": self._llm,
            "system_prompt": self.system_prompt,
        }

        tools = self.tools
        if tools:
            agent_kwargs["tools"] = tools

        agent_kwargs.update(self.extra_llm_kwargs)

        self._agent = create_agent(**agent_kwargs)

        # 包装 invoke，自动添加 recursion_limit
        original_invoke = self._agent.invoke

        def invoke_with_config(input_data, config=None):
            if config is None:
                config = {}
            if "recursion_limit" not in config:
                config["recursion_limit"] = self.recursion_limit
            return original_invoke(input_data, config=config)

        self._agent.invoke = invoke_with_config
        self._built = True
        self.logger.info(f"Agent [{self.name}] 构建完成，工具数: {len(tools)}")
        return self._agent

    # ── 运行接口 ──────────────────────────────────────────

    def run(
        self,
        user_message: str,
        chat_history: Optional[list] = None,
        **kwargs,
    ) -> str:
        """
        运行 Agent，返回文本回复。

        参数:
            user_message: 用户消息
            chat_history: 历史对话 [{"role": "user/assistant", "content": "..."}]
            **kwargs: 传递给 agent.invoke 的其他参数

        返回:
            Agent 的文本回复
        """
        agent = self.build()
        messages = list(chat_history) if chat_history else []
        messages.append({"role": "user", "content": user_message})

        self.logger.debug(f"执行: {user_message[:100]}...")
        result = agent.invoke({"messages": messages}, **kwargs)

        return self._extract_reply(result)

    def invoke(self, messages: list, **kwargs) -> dict:
        """
        直接调用 Agent，返回完整结果。
        """
        agent = self.build()
        return agent.invoke({"messages": messages}, **kwargs)

    async def arun(
        self,
        user_message: str,
        chat_history: Optional[list] = None,
        **kwargs,
    ) -> str:
        """异步运行 Agent"""
        agent = self.build()
        messages = list(chat_history) if chat_history else []
        messages.append({"role": "user", "content": user_message})

        result = await agent.ainvoke({"messages": messages}, **kwargs)
        return self._extract_reply(result)

    def stream(
        self,
        user_message: str,
        chat_history: Optional[list] = None,
    ):
        """
        流式运行 Agent，逐步返回事件。

        使用方式:
            for event in agent.stream("你好"):
                print(event)
        """
        agent = self.build()
        messages = list(chat_history) if chat_history else []
        messages.append({"role": "user", "content": user_message})

        return agent.stream({"messages": messages})

    # ── 回调 ──────────────────────────────────────────────

    def on_message(self, callback: Callable):
        """注册消息回调"""
        self._callbacks.append(callback)

    def _notify_callbacks(self, event_type: str, data: Any):
        for cb in self._callbacks:
            try:
                cb(event_type, data)
            except Exception as e:
                self.logger.warning(f"回调异常: {e}")

    # ── 辅助 ──────────────────────────────────────────────

    @staticmethod
    def _extract_reply(result: dict) -> str:
        """从 Agent 结果中提取文本回复"""
        if isinstance(result, dict) and "messages" in result:
            for msg in reversed(result["messages"]):
                if hasattr(msg, "content") and getattr(msg, "type", "") == "ai":
                    # 跳过只有 tool_calls 没有文字的 AI 消息
                    tcs = getattr(msg, "tool_calls", None)
                    content = msg.content
                    if isinstance(content, list):
                        content = "".join(
                            block.get("text", "") if isinstance(block, dict) else str(block)
                            for block in content
                        )
                    if content and str(content).strip():
                        return str(content)
        return str(result)

    @staticmethod
    def _messages_to_dicts(messages: list) -> list[dict]:
        """将 LangChain Message 对象转为可序列化的 dict 列表"""
        role_map = {
            "human": "user", "ai": "assistant",
            "tool": "tool", "system": "system",
        }
        safe = []
        for m in messages:
            try:
                role = role_map.get(getattr(m, "type", ""), "assistant")
                content = getattr(m, "content", "")
                if isinstance(content, list):
                    content = "".join(
                        b.get("text", "") if isinstance(b, dict) else str(b)
                        for b in content
                    )
                entry = {"role": role, "content": str(content) if content else ""}

                tcs = getattr(m, "tool_calls", None)
                if tcs:
                    entry["tool_calls"] = []
                    for i, tc in enumerate(tcs if isinstance(tcs, list) else [tcs]):
                        entry["tool_calls"].append({
                            "id": str(getattr(tc, "id", None) or f"call_{i}"),
                            "name": str(getattr(tc, "name", "")),
                            "args": getattr(tc, "args", {}),
                        })
                tcid = getattr(m, "tool_call_id", None)
                if tcid:
                    entry["tool_call_id"] = str(tcid)
                safe.append(entry)
            except Exception:
                pass
        return safe

    def __repr__(self) -> str:
        return f"<{self.name} provider={self._llm.model_name if hasattr(self._llm, 'model_name') else '?'}>"
