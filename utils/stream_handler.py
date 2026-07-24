"""
流式输出处理器 — 实时显示 LLM 输出
"""

import sys
from typing import Optional, Callable, Any
from langchain_core.callbacks import BaseCallbackHandler


class StreamHandler(BaseCallbackHandler):
    """
    流式输出回调处理器。

    使用方式:
        from core.llm_factory import create_llm
        llm = create_llm(streaming=True, callbacks=[StreamHandler()])
        llm.invoke("你好")
    """

    def __init__(
        self,
        on_token: Optional[Callable[[str], None]] = None,
        on_start: Optional[Callable[[], None]] = None,
        on_end: Optional[Callable[[], None]] = None,
    ):
        super().__init__()
        self.on_token = on_token or (lambda t: sys.stdout.write(t))
        self.on_start_cb = on_start or (lambda: None)
        self.on_end_cb = on_end or (lambda: print())

    def on_llm_new_token(self, token: str, **kwargs) -> None:
        self.on_token(token)

    def on_llm_start(self, *args, **kwargs) -> None:
        self.on_start_cb()

    def on_llm_end(self, *args, **kwargs) -> None:
        self.on_end_cb()


class BufferedStreamHandler(BaseCallbackHandler):
    """
    带缓冲的流式处理器 — 收集所有 token 到列表。
    """

    def __init__(self):
        super().__init__()
        self.tokens: list[str] = []
        self.finished: bool = False

    def on_llm_new_token(self, token: str, **kwargs) -> None:
        self.tokens.append(token)

    def on_llm_end(self, *args, **kwargs) -> None:
        self.finished = True

    def get_text(self) -> str:
        """获取完整文本"""
        return "".join(self.tokens)

    def reset(self):
        """重置"""
        self.tokens.clear()
        self.finished = False


class ToolCallHandler(BaseCallbackHandler):
    """
    工具调用监控处理器。
    """

    def __init__(self, verbose: bool = True):
        super().__init__()
        self.verbose = verbose
        self.tool_calls: list[dict] = []

    def on_tool_start(self, serialized, input_str: str, **kwargs) -> None:
        tool_name = serialized.get("name", "unknown")
        entry = {
            "name": tool_name,
            "input": input_str,
            "start_time": "",
        }
        self.tool_calls.append(entry)
        if self.verbose:
            print(f"\n🔧 调用工具: {tool_name}")

    def on_tool_end(self, output: str, **kwargs) -> None:
        if self.tool_calls:
            self.tool_calls[-1]["output"] = output[:500]
        if self.verbose:
            preview = output[:150] + "..." if len(output) > 150 else output
            print(f"   ✓ 结果: {preview}")
