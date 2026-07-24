"""
顺序链 — 多步骤任务流水线
"""

from typing import Any, Callable, Optional
from langchain_core.language_models import BaseChatModel
from langchain_core.runnables import RunnableSequence, RunnableLambda


class SequentialChain:
    """
    顺序执行链 — 将多个步骤按顺序串联。

    每一步的输出作为下一步的输入。

    使用示例:
        chain = SequentialChain(llm)

        # 添加步骤
        chain.add_step("翻译成英文")
        chain.add_step("用英文总结为50词以内")
        chain.add_step("把总结翻译回中文")

        result = chain.run("这是一段很长的中文文章...")
    """

    def __init__(self, llm: BaseChatModel):
        self.llm = llm
        self._steps: list[dict] = []

    def add_step(
        self,
        instruction: str,
        transform_fn: Optional[Callable[[str], str]] = None,
        **kwargs,
    ):
        """
        添加一个处理步骤。

        参数:
            instruction: 该步骤的指令（注入到 prompt 中）
            transform_fn: 可选，对 LLM 输出的后处理函数
            **kwargs: 传递给 LLM 的参数
        """
        self._steps.append({
            "instruction": instruction,
            "transform": transform_fn,
            "llm_kwargs": kwargs,
        })

    def run(self, input_text: str, verbose: bool = False) -> str:
        """
        按顺序执行所有步骤。

        参数:
            input_text: 初始输入文本
            verbose: 是否打印中间步骤

        返回: 最终输出
        """
        current = input_text

        for i, step in enumerate(self._steps):
            if verbose:
                print(f"\n--- 步骤 {i + 1}: {step['instruction'][:60]}... ---")

            prompt = (
                f"{step['instruction']}\n\n"
                f"输入内容：\n{current}\n\n"
                f"请按指令处理："
            )

            result = self.llm.invoke(prompt)
            output = result.content if hasattr(result, "content") else str(result)

            if step["transform"]:
                output = step["transform"](output)

            if verbose:
                preview = output[:200] + "..." if len(output) > 200 else output
                print(f"输出: {preview}")

            current = output

        return current

    def run_interactive(self, input_text: str) -> list:
        """运行并返回所有中间结果"""
        results = []
        current = input_text

        for i, step in enumerate(self._steps):
            prompt = (
                f"{step['instruction']}\n\n"
                f"输入内容：\n{current}\n\n"
                f"请按指令处理："
            )

            result = self.llm.invoke(prompt)
            output = result.content if hasattr(result, "content") else str(result)

            if step["transform"]:
                output = step["transform"](output)

            results.append({
                "step": i + 1,
                "instruction": step["instruction"],
                "input": current[:500],
                "output": output,
            })
            current = output

        return results


class SimpleRouter:
    """
    简单路由器 — 根据输入内容选择不同的处理分支。
    """

    def __init__(self, llm: BaseChatModel):
        self.llm = llm
        self._routes: dict[str, str] = {}

    def add_route(self, keyword: str, system_prompt: str):
        """添加路由规则"""
        self._routes[keyword] = system_prompt

    def route(self, user_input: str) -> str:
        """
        根据输入内容匹配路由并返回处理结果。

        参数:
            user_input: 用户输入

        返回: 匹配路由的回复
        """
        # 关键词匹配
        matched_prompt = None
        for keyword, prompt in self._routes.items():
            if keyword.lower() in user_input.lower():
                matched_prompt = prompt
                break

        if matched_prompt is None:
            matched_prompt = "你是一个通用助手，请回答用户的问题。"

        result = self.llm.invoke(
            f"{matched_prompt}\n\n用户问题：{user_input}"
        )
        return result.content if hasattr(result, "content") else str(result)
