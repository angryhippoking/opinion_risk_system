"""
结构化输出 Agent — 强制输出指定格式的 JSON
适合数据提取、表单填写、API 响应格式化等场景
"""

import json
from typing import Optional, Type, Any

from langchain_core.language_models import BaseChatModel
from pydantic import BaseModel

from .base import BaseAgent
from .prompts.system_prompts import STRUCTURED_OUTPUT_SYSTEM_PROMPT


class StructuredOutputAgent(BaseAgent):
    """
    结构化输出 Agent。

    通过 Pydantic 模型或 JSON Schema 约束输出格式，
    确保 AI 回复符合期望的数据结构。

    使用示例:
        from pydantic import BaseModel

        class PersonInfo(BaseModel):
            name: str
            age: int
            occupation: str

        agent = StructuredOutputAgent(output_schema=PersonInfo)
        result = agent.extract("我叫张三，今年28岁，是一名软件工程师")
        # result = {"name": "张三", "age": 28, "occupation": "软件工程师"}
    """

    def __init__(
        self,
        output_schema: Optional[Type[BaseModel]] = None,
        llm: Optional[BaseChatModel] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.0,  # 结构化输出建议低温
        recursion_limit: int = 10,
        name: str = "StructuredOutputAgent",
        **kwargs,
    ):
        super().__init__(
            llm=llm, provider=provider, model=model,
            temperature=temperature, recursion_limit=recursion_limit,
            name=name, **kwargs,
        )
        self.output_schema = output_schema
        self._system_prompt: str = STRUCTURED_OUTPUT_SYSTEM_PROMPT
        self._tools: list = []

    @property
    def system_prompt(self) -> str:
        return self._system_prompt

    @property
    def tools(self) -> list:
        return self._tools

    def set_system_prompt(self, prompt: str):
        self._system_prompt = prompt
        self._built = False

    def set_schema(self, schema: Type[BaseModel]):
        """设置输出 Schema"""
        self.output_schema = schema
        self._built = False

    # ── 结构化提取 ────────────────────────────────────────

    def extract(self, text: str, instruction: str = "") -> Any:
        """
        从文本中提取结构化信息。

        参数:
            text: 待提取的文本
            instruction: 额外的提取指令

        返回:
            提取结果（dict 或 Pydantic 模型实例）
        """
        if self.output_schema:
            schema_json = json.dumps(self.output_schema.model_json_schema(),
                                     ensure_ascii=False, indent=2)
            prompt = (
                f"{instruction}\n\n" if instruction else ""
                f"请从以下文本中提取信息，按指定 JSON Schema 输出：\n\n"
                f"```json\n{schema_json}\n```\n\n"
                f"文本内容：\n{text}"
            )
        else:
            prompt = (
                f"{instruction}\n\n" if instruction else ""
                f"请从以下文本中提取关键信息，以 JSON 格式输出：\n\n{text}"
            )

        raw = self.run(prompt)

        # 尝试解析 JSON
        try:
            # 查找 JSON 块
            import re
            json_match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', raw)
            if json_match:
                data = json.loads(json_match.group(1))
            else:
                data = json.loads(raw)

            # 如果指定了 schema，尝试实例化
            if self.output_schema:
                return self.output_schema.model_validate(data)
            return data
        except (json.JSONDecodeError, Exception) as e:
            self.logger.warning(f"JSON 解析失败: {e}")
            return raw

    def classify(self, text: str, labels: list[str]) -> dict:
        """
        文本分类。

        参数:
            text: 待分类文本
            labels: 分类标签列表

        返回:
            {"label": "分类结果", "confidence": 0.95}
        """
        prompt = (
            f"请将以下文本分类到以下类别之一：{', '.join(labels)}\n\n"
            f"文本：{text}\n\n"
            f"请以 JSON 格式输出：{{\"label\": \"分类结果\", \"confidence\": 0.0-1.0, \"reason\": \"分类理由\"}}"
        )
        return self.extract(prompt)
