"""
代码执行工具 — Python REPL、Shell 命令
"""

import subprocess
import sys
import io
import traceback
from contextlib import redirect_stdout, redirect_stderr

from langchain_core.tools import tool


@tool
def python_repl(code: str, timeout: int = 30) -> str:
    """
    执行 Python 代码并返回输出。
    适用于计算、数据处理、代码验证等需要运行 Python 的场景。

    参数:
        code: 要执行的 Python 代码
        timeout: 超时秒数（默认30）

    返回: 标准输出和标准错误
    """
    # 安全限制
    blocked = ["os.system", "subprocess", "__import__", "eval(", "exec(",
               "open(", "compile(", "globals()", "__builtins__"]
    code_lower = code.lower()
    for keyword in blocked:
        if keyword in code_lower:
            return f"❌ 安全限制：不允许使用 '{keyword}'"

    # 限制代码长度
    if len(code) > 5000:
        return "❌ 代码过长（>5000 字符）"

    stdout_capture = io.StringIO()
    stderr_capture = io.StringIO()

    try:
        with redirect_stdout(stdout_capture), redirect_stderr(stderr_capture):
            exec_globals = {
                "__builtins__": {
                    "print": print, "len": len, "range": range,
                    "int": int, "float": float, "str": str, "bool": bool,
                    "list": list, "dict": dict, "set": set, "tuple": tuple,
                    "sum": sum, "min": min, "max": max, "sorted": sorted,
                    "abs": abs, "round": round, "enumerate": enumerate,
                    "zip": zip, "map": map, "filter": filter,
                    "any": any, "all": all, "isinstance": isinstance,
                    "type": type, "len": len,
                }
            }
            exec(code, exec_globals)
    except Exception:
        stderr_capture.write(traceback.format_exc())

    output = stdout_capture.getvalue()
    errors = stderr_capture.getvalue()

    result = []
    if output:
        result.append(f"```\n{output.rstrip()}\n```")
    if errors:
        result.append(f"❌ 错误:\n```\n{errors.rstrip()}\n```")
    if not result:
        result.append("(无输出)")

    return "\n".join(result)


@tool
def calculator(expression: str) -> str:
    """
    安全地计算数学表达式。支持 +, -, *, /, **, %, //, () 以及 math 模块函数。

    参数:
        expression: 数学表达式，如 "sqrt(144) + log10(1000)"

    返回: 计算结果
    """
    import math
    safe_dict = {
        "abs": abs, "round": round, "min": min, "max": max,
        "sum": sum, "pow": pow, "divmod": divmod,
        "int": int, "float": float, "complex": complex,
    }
    # 添加 math 函数
    for name in dir(math):
        if not name.startswith("_"):
            safe_dict[name] = getattr(math, name)

    safe_dict["__builtins__"] = {}

    try:
        result = eval(expression, {"__builtins__": {}}, safe_dict)
        if isinstance(result, float):
            # 合理的精度
            result = round(result, 10)
        return f"```\n{expression} = {result}\n```"
    except Exception as e:
        return f"❌ 计算错误: {e}"


@tool
def shell_command(command: str, timeout: int = 60, workdir: str = ".") -> str:
    """
    执行 Shell 命令（非交互式）。仅用于安全的操作如查看文件、运行脚本等。

    参数:
        command: Shell 命令
        timeout: 超时秒数
        workdir: 工作目录

    返回: 命令输出
    """
    # 危险命令黑名单
    dangerous = ["rm -rf", "format", "mkfs", "dd if=", "> /dev/",
                 "shutdown", "reboot", "chmod 777", "del /f", "rd /s"]
    cmd_lower = command.lower()
    for d in dangerous:
        if d in cmd_lower:
            return f"❌ 安全限制：禁止执行危险命令 '{d}'"

    try:
        result = subprocess.run(
            command, shell=True, capture_output=True,
            text=True, timeout=timeout, cwd=workdir,
        )
        output = []
        if result.stdout:
            output.append(f"```\n{result.stdout.rstrip()[-3000:]}\n```")
        if result.stderr:
            output.append(f"stderr:\n```\n{result.stderr.rstrip()[-1000:]}\n```")
        if result.returncode != 0:
            output.append(f"(退出码: {result.returncode})")
        return "\n".join(output) if output else "(无输出)"
    except subprocess.TimeoutExpired:
        return f"❌ 命令超时 ({timeout}s): {command[:100]}"
    except Exception as e:
        return f"❌ 执行失败: {e}"
