"""
对话记忆模块 — 多种记忆策略
"""

from typing import Optional
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage


class ConversationMemory:
    """
    滑动窗口对话记忆。

    保留最近 N 轮对话，超出后自动丢弃旧消息。
    适合多轮对话场景。

    使用示例:
        memory = ConversationMemory(max_messages=10)
        memory.add_user_message("你好")
        memory.add_ai_message("你好！有什么可以帮助你的？")
        history = memory.get_messages()
    """

    def __init__(self, max_messages: int = 20, system_prompt: Optional[str] = None):
        self.max_messages = max_messages
        self._messages: list[dict] = []
        if system_prompt:
            self._messages.append({"role": "system", "content": system_prompt})

    def add_user_message(self, content: str):
        """添加用户消息"""
        self._messages.append({"role": "user", "content": content})
        self._trim()

    def add_ai_message(self, content: str):
        """添加 AI 消息"""
        self._messages.append({"role": "assistant", "content": content})
        self._trim()

    def add_system_message(self, content: str):
        """添加系统消息"""
        self._messages.append({"role": "system", "content": content})

    def add_message(self, role: str, content: str):
        """通用添加消息"""
        self._messages.append({"role": role, "content": content})
        self._trim()

    def get_messages(self) -> list[dict]:
        """获取所有消息（副本）"""
        return list(self._messages)

    def get_last_n(self, n: int) -> list[dict]:
        """获取最近 N 条消息"""
        return self._messages[-n:]

    def clear(self):
        """清空记忆"""
        self._messages.clear()

    def _trim(self):
        """超过最大消息数时裁剪"""
        if len(self._messages) > self.max_messages:
            # 保留 system 消息 + 最近的消息
            system_msgs = [m for m in self._messages if m["role"] == "system"]
            non_system = [m for m in self._messages if m["role"] != "system"]
            overflow = len(non_system) - (self.max_messages - len(system_msgs))
            if overflow > 0:
                non_system = non_system[overflow:]
            self._messages = system_msgs + non_system

    def summarize(self, llm) -> str:
        """
        对当前对话生成摘要（用于长对话压缩）。
        """
        if len(self._messages) < 6:
            return "对话较短，无需摘要"

        # 构建摘要提示
        history_text = "\n".join(
            f"{m['role']}: {m['content'][:200]}"
            for m in self._messages[-20:]
        )

        prompt = (
            "请用一段话（不超过200字）总结以下对话的主要内容：\n\n"
            f"{history_text}\n\n"
            "摘要："
        )

        try:
            result = llm.invoke(prompt)
            summary = result.content if hasattr(result, "content") else str(result)
            # 用摘要替换历史
            self._messages = [
                {"role": "system", "content": f"[对话历史摘要] {summary}"}
            ]
            return summary
        except Exception as e:
            return f"摘要生成失败: {e}"

    def to_string(self) -> str:
        """转为文本格式"""
        return "\n".join(
            f"[{m['role']}] {m['content'][:100]}..."
            for m in self._messages
        )

    def __len__(self) -> int:
        return len(self._messages)

    def __repr__(self) -> str:
        return f"<ConversationMemory messages={len(self._messages)} max={self.max_messages}>"


class SummaryMemory:
    """
    摘要记忆 — 自动将长对话压缩为摘要。

    当对话超过阈值时，自动触发摘要生成，用摘要替代早期对话。
    保持 token 用量可控的同时不丢失关键信息。
    """

    def __init__(
        self,
        max_messages: int = 20,
        summary_threshold: int = 10,
    ):
        """
        参数:
            max_messages: 最大保留消息数
            summary_threshold: 触发摘要的消息数阈值
        """
        self.max_messages = max_messages
        self.summary_threshold = summary_threshold
        self._messages: list[dict] = []
        self._summary: str = ""

    def add_user_message(self, content: str):
        self._messages.append({"role": "user", "content": content})
        self._maybe_summarize()

    def add_ai_message(self, content: str):
        self._messages.append({"role": "assistant", "content": content})
        self._maybe_summarize()

    def add_message(self, role: str, content: str):
        self._messages.append({"role": role, "content": content})
        self._maybe_summarize()

    def get_messages(self) -> list[dict]:
        msgs = list(self._messages)
        if self._summary:
            msgs.insert(0, {"role": "system",
                          "content": f"[对话历史摘要] {self._summary}"})
        return msgs

    def get_summary(self) -> str:
        return self._summary

    def clear(self):
        self._messages.clear()
        self._summary = ""

    def _maybe_summarize(self):
        if len(self._messages) <= self.summary_threshold:
            return
        # 简单实现：取前一半做简要概述
        recent = self._messages[-self.summary_threshold // 2:]
        old = self._messages[:-self.summary_threshold // 2]
        if old and not self._summary:
            preview = "；".join(
                f"{m['role']}: {m['content'][:50]}"
                for m in old[:5]
            )
            self._summary = f"历史讨论涉及: {preview}..."
        self._messages = recent

    def __len__(self) -> int:
        return len(self._messages)
