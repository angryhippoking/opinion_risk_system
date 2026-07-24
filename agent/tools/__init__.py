"""
工具集 — 开箱即用的 LangChain 工具

使用方式:
    from tools import web_search, calculator, read_file, python_repl
    from tools import ALL_TOOLS  # 所有工具的列表

按类别导入:
    from tools.web_tools import web_search, web_fetch, wikipedia_search
    from tools.file_tools import read_file, write_file, list_files
    from tools.code_tools import python_repl, calculator, shell_command
    from tools.data_tools import get_current_time, date_calculator, text_stats, json_formatter
"""

from .web_tools import web_search, web_fetch, wikipedia_search
from .file_tools import read_file, write_file, list_files, read_json, read_csv
from .code_tools import python_repl, calculator, shell_command
from .data_tools import get_current_time, date_calculator, date_diff, text_stats, json_formatter
from .reporter_tools import (
    query_opinions_by_timerange,
    query_alerts_by_timerange,
    save_report_to_db,
)

# 所有内置工具
ALL_TOOLS = [
    # Web
    web_search, web_fetch, wikipedia_search,
    # File
    read_file, write_file, list_files, read_json, read_csv,
    # Code
    python_repl, calculator, shell_command,
    # Data
    get_current_time, date_calculator, date_diff, text_stats, json_formatter,
]

# 按场景分组的工具集
WEB_TOOLS = [web_search, web_fetch, wikipedia_search]
FILE_TOOLS = [read_file, write_file, list_files, read_json, read_csv]
CODE_TOOLS = [python_repl, calculator, shell_command]
DATA_TOOLS = [get_current_time, date_calculator, date_diff, text_stats, json_formatter]

__all__ = [
    # Web
    "web_search", "web_fetch", "wikipedia_search",
    # File
    "read_file", "write_file", "list_files", "read_json", "read_csv",
    # Code
    "python_repl", "calculator", "shell_command",
    # Data
    "get_current_time", "date_calculator", "date_diff", "text_stats", "json_formatter",
    # Reporter
    "query_opinions_by_timerange", "query_alerts_by_timerange", "save_report_to_db",
    # Collections
    "ALL_TOOLS", "WEB_TOOLS", "FILE_TOOLS", "CODE_TOOLS", "DATA_TOOLS",
]
