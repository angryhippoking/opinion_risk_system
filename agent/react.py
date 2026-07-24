"""
ReAct Agent — Reasoning + Acting 循环
最经典的 LangChain Agent 类型，适合需要多步推理的任务
"""

from typing import Optional, Callable

from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool

from .base import BaseAgent
from .prompts.system_prompts import REACT_SYSTEM_PROMPT


class ReActAgent(BaseAgent):
    """
    ReAct (Reasoning + Acting) Agent。

    工作流程:
        1. Thought: 分析当前状态，思考下一步
        2. Action: 选择合适的工具并调用
        3. Observation: 观察工具返回结果
        4. 重复 1-3，直到可以给出最终答案

    适用场景:
        - 多步推理任务
        - 需要使用外部工具的任务
        - 信息检索与分析
        - 复杂计算

    使用示例:
        from tools.web_tools import web_search, web_fetch
        from tools.data_tools import calculator

        agent = ReActAgent(temperature=0.3)
        agent.add_tools([web_search, web_fetch, calculator])
        result = agent.run("2024年诺贝尔物理学奖得主是谁？他的年龄是多少？")
    """

    def __init__(
        self,
        llm: Optional[BaseChatModel] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.3,
        recursion_limit: int = 25,
        name: str = "ReActAgent",
        **kwargs,
    ):
        super().__init__(
            llm=llm, provider=provider, model=model,
            temperature=temperature, recursion_limit=recursion_limit,
            name=name, **kwargs,
        )
        self._tools: list = []
        self._system_prompt: str = REACT_SYSTEM_PROMPT

    @property
    def system_prompt(self) -> str:
        return self._system_prompt

    @property
    def tools(self) -> list:
        return self._tools

    def set_system_prompt(self, prompt: str):
        """设置系统提示词"""
        self._system_prompt = prompt
        self._built = False

    def add_tools(self, tools: list):
        """添加工具"""
        self._tools.extend(tools)
        self._built = False

    def add_tool(self, tool):
        """添加单个工具"""
        self._tools.append(tool)
        self._built = False

    def clear_tools(self):
        """清空工具"""
        self._tools.clear()
        self._built = False
