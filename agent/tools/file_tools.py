"""
文件操作工具 — 读写、搜索文件
"""

import os
import json
import csv
from pathlib import Path
from datetime import datetime

from langchain_core.tools import tool

# 默认工作目录
DEFAULT_DIR = Path(__file__).resolve().parent.parent


@tool
def read_file(filepath: str, encoding: str = "utf-8") -> str:
    """
    读取文件内容。支持 .txt, .md, .py, .json, .csv 等文本文件。

    参数:
        filepath: 文件路径（绝对路径或相对于项目根目录的路径）
        encoding: 文件编码，默认 utf-8

    返回: 文件内容（最多 8000 字符）
    """
    path = Path(filepath)
    if not path.is_absolute():
        path = DEFAULT_DIR / filepath

    if not path.exists():
        return f"❌ 文件不存在: {path}"

    if path.stat().st_size > 1_000_000:  # 1MB 限制
        return f"❌ 文件过大 ({path.stat().st_size / 1024 / 1024:.1f} MB)，请使用其他方式处理"

    try:
        with open(path, "r", encoding=encoding) as f:
            content = f.read()

        max_len = 8000
        if len(content) > max_len:
            lines = content[:max_len].count("\n")
            content = content[:max_len] + f"\n\n... (截断，共 {len(content)} 字符，{lines}+ 行)"

        ext = path.suffix
        lang_map = {".py": "python", ".js": "javascript", ".ts": "typescript",
                    ".json": "json", ".html": "html", ".css": "css",
                    ".md": "markdown", ".sql": "sql", ".yaml": "yaml",
                    ".yml": "yaml", ".sh": "bash"}
        lang = lang_map.get(ext, "")

        return f"## {path.name}\n\n```{lang}\n{content}\n```"
    except UnicodeDecodeError:
        return f"❌ 无法以 {encoding} 编码读取文件: {path}"
    except Exception as e:
        return f"❌ 读取失败: {e}"


@tool
def write_file(filepath: str, content: str, append: bool = False) -> str:
    """
    写入内容到文件。自动创建父目录。

    参数:
        filepath: 文件路径
        content: 要写入的内容
        append: 是否追加（默认覆盖）

    返回: 操作结果
    """
    path = Path(filepath)
    if not path.is_absolute():
        path = DEFAULT_DIR / filepath

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        mode = "a" if append else "w"
        with open(path, mode, encoding="utf-8") as f:
            f.write(content)

        action = "追加" if append else "写入"
        size = len(content.encode("utf-8"))
        return f"✅ 已{action} {path} ({size} 字节)"
    except Exception as e:
        return f"❌ 写入失败: {e}"


@tool
def list_files(directory: str = ".", pattern: str = "*") -> str:
    """
    列出目录中的文件。

    参数:
        directory: 目录路径
        pattern: 文件匹配模式（如 "*.py", "*.md"）

    返回: 文件列表
    """
    from pathlib import Path
    dir_path = Path(directory)
    if not dir_path.is_absolute():
        dir_path = DEFAULT_DIR / directory

    if not dir_path.exists():
        return f"❌ 目录不存在: {dir_path}"

    try:
        files = sorted(dir_path.glob(pattern))
        if not files:
            return f"目录 {dir_path} 中没有匹配 '{pattern}' 的文件。"

        lines = [f"## {dir_path} (匹配: {pattern})\n"]
        for f in files:
            if f.is_file():
                size = f.stat().st_size
                if size < 1024:
                    size_str = f"{size}B"
                elif size < 1024 * 1024:
                    size_str = f"{size / 1024:.1f}KB"
                else:
                    size_str = f"{size / 1024 / 1024:.1f}MB"
                mtime = datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
                lines.append(f"- {f.name} ({size_str}, {mtime})")
            elif f.is_dir():
                lines.append(f"- 📁 {f.name}/")

        return "\n".join(lines)
    except Exception as e:
        return f"❌ 列出失败: {e}"


@tool
def read_json(filepath: str) -> str:
    """
    读取 JSON 文件并以美化的格式返回。

    参数:
        filepath: JSON 文件路径

    返回: 格式化后的 JSON 内容
    """
    path = Path(filepath)
    if not path.is_absolute():
        path = DEFAULT_DIR / filepath

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return f"## {path.name}\n\n```json\n{json.dumps(data, ensure_ascii=False, indent=2)}\n```"
    except json.JSONDecodeError as e:
        return f"❌ JSON 解析失败: {e}"
    except FileNotFoundError:
        return f"❌ 文件不存在: {path}"
    except Exception as e:
        return f"❌ 读取失败: {e}"


@tool
def read_csv(filepath: str, max_rows: int = 20) -> str:
    """
    读取 CSV 文件并返回表格摘要。

    参数:
        filepath: CSV 文件路径
        max_rows: 最大显示行数

    返回: CSV 内容概览
    """
    path = Path(filepath)
    if not path.is_absolute():
        path = DEFAULT_DIR / filepath

    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            rows = list(reader)

        if not rows:
            return "空文件"

        headers = rows[0]
        data = rows[1:]

        lines = [f"## {path.name} ({len(data)} 行 × {len(headers)} 列)\n"]
        lines.append("| " + " | ".join(headers) + " |")
        lines.append("|" + "|".join(["---"] * len(headers)) + "|")

        for row in data[:max_rows]:
            lines.append("| " + " | ".join(row) + " |")

        if len(data) > max_rows:
            lines.append(f"\n... (还有 {len(data) - max_rows} 行)")

        return "\n".join(lines)
    except Exception as e:
        return f"❌ 读取 CSV 失败: {e}"
