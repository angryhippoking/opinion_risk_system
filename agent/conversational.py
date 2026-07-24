"""
对话 Agent — 带记忆的多轮对话 Agent
适合聊天、客服、陪伴等场景
"""

from typing import Optional

from langchain_core.language_models import BaseChatModel

from .base import BaseAgent
from .memory.conversation_memory import ConversationMemory
from .prompts.system_prompts import CONVERSATIONAL_SYSTEM_PROMPT


class ConversationalAgent(BaseAgent):
    """
    对话 Agent，内置会话记忆。

    特性:
        - 自动管理对话历史
        - 支持滑动窗口记忆（保留最近 N 轮）
        - 支持摘要记忆（长对话自动压缩）
        - 可选工具调用

    使用示例:
        agent = ConversationalAgent(temperature=0.7)
        agent.set_system_prompt("你是一个友好的英语外教。")
        agent.run("Hello!")
        agent.run("What's the weather like?")  # 记住之前的对话
    """

    def __init__(
        self,
        llm: Optional[BaseChatModel] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        recursion_limit: int = 15,
        name: str = "ConversationalAgent",
        memory_size: int = 20,
        **kwargs,
    ):
        super().__init__(
            llm=llm, provider=provider, model=model,
            temperature=temperature, recursion_limit=recursion_limit,
            name=name, **kwargs,
        )
        self._tools: list = []
        self._system_prompt: str = CONVERSATIONAL_SYSTEM_PROMPT
        self.memory = ConversationMemory(max_messages=memory_size)

    @property
    def system_prompt(self) -> str:
        return self._system_prompt

    @property
    def tools(self) -> list:
        return self._tools

    def set_system_prompt(self, prompt: str):
        self._system_prompt = prompt
        self._built = False

    def add_tools(self, tools: list):
        self._tools.extend(tools)
        self._built = False

    def add_tool(self, tool):
        self._tools.append(tool)
        self._built = False

    # ── 带记忆的对话 ──────────────────────────────────────

    def chat(self, user_message: str) -> str:
        """发送消息并获取回复（自动维护对话历史）"""
        history = self.memory.get_messages()
        reply = self.run(user_message, chat_history=history)
        self.memory.add_user_message(user_message)
        self.memory.add_ai_message(reply)
        return reply

    def clear_memory(self):
        """清空对话记忆"""
        self.memory.clear()
        self.logger.info("记忆已清空")

    def get_history(self) -> list:
        """获取对话历史"""
        return self.memory.get_messages()

    def summarize_history(self) -> str:
        """对当前对话历史生成摘要"""
        return self.memory.summarize(self._llm)
