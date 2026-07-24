"""
数据处理工具 — 日期时间、文本处理、格式转换
"""

import json
from datetime import datetime, timedelta

from langchain_core.tools import tool


@tool
def get_current_time(format: str = "%Y-%m-%d %H:%M:%S") -> str:
    """
    获取当前日期和时间。

    参数:
        format: 时间格式字符串

    返回: 当前时间字符串
    """
    now = datetime.now()
    return json.dumps({
        "datetime": now.strftime(format),
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "weekday": ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][now.weekday()],
        "week_number": now.isocalendar()[1],
        "timestamp": int(now.timestamp()),
        "timezone": "local",
    }, ensure_ascii=False, indent=2)


@tool
def date_calculator(
    start_date: str,
    operation: str = "add",
    days: int = 0,
    months: int = 0,
    years: int = 0,
) -> str:
    """
    日期计算工具。计算两个日期的间隔、或在日期上加减天数/月数/年数。

    参数:
        start_date: 起始日期 (YYYY-MM-DD)
        operation: 操作类型 (add | subtract | diff)，diff 需提供 end_date
        days: 加减天数（diff 时忽略）
        months: 加减月数
        years: 加减年数

    返回: 计算结果
    """
    try:
        d = datetime.strptime(start_date, "%Y-%m-%d")
    except ValueError:
        return "❌ 日期格式无效，请使用 YYYY-MM-DD"

    if operation == "add":
        # 简化的月/年加减
        total_days = days + months * 30 + years * 365
        result = d + timedelta(days=total_days)
        return f"📅 {start_date} + {years}年{months}月{days}天 = **{result.strftime('%Y-%m-%d')}** ({['周一','周二','周三','周四','周五','周六','周日'][result.weekday()]})"

    elif operation == "subtract":
        total_days = days + months * 30 + years * 365
        result = d - timedelta(days=total_days)
        return f"📅 {start_date} - {years}年{months}月{days}天 = **{result.strftime('%Y-%m-%d')}** ({['周一','周二','周三','周四','周五','周六','周日'][result.weekday()]})"

    elif operation == "diff":
        return "❌ 请使用 date_diff 工具计算两个日期的差值"

    return "❌ 无效操作"


@tool
def date_diff(date1: str, date2: str) -> str:
    """
    计算两个日期之间的天数差。

    参数:
        date1: 第一个日期 (YYYY-MM-DD)
        date2: 第二个日期 (YYYY-MM-DD)

    返回: 天数差
    """
    try:
        d1 = datetime.strptime(date1, "%Y-%m-%d")
        d2 = datetime.strptime(date2, "%Y-%m-%d")
        diff = abs((d2 - d1).days)
        return f"📅 {date1} → {date2}: **{diff} 天** (约 {diff/7:.1f} 周 / {diff/30:.1f} 月)"
    except ValueError:
        return "❌ 日期格式无效，请使用 YYYY-MM-DD"


@tool
def text_stats(text: str) -> str:
    """
    分析文本统计信息：字符数、词数、行数等。

    参数:
        text: 要分析的文本

    返回: 统计信息
    """
    lines = text.split("\n")
    words = text.split()

    char_count = len(text)
    char_no_space = len(text.replace(" ", "").replace("\n", ""))
    word_count = len(words)
    line_count = len(lines)
    unique_words = len(set(w.lower() for w in words))

    # 估算阅读时间
    read_time_min = max(1, word_count // 200)

    return json.dumps({
        "字符数（含空格）": char_count,
        "字符数（不含空格）": char_no_space,
        "词数": word_count,
        "行数": line_count,
        "不重复词数": unique_words,
        "词汇多样性": f"{unique_words / max(word_count, 1) * 100:.1f}%",
        "预估阅读时间": f"{read_time_min} 分钟 ({word_count} 词 @ 200词/分钟)",
    }, ensure_ascii=False, indent=2)


@tool
def json_formatter(json_string: str, indent: int = 2) -> str:
    """
    格式化 JSON 字符串，或从文本中提取并格式化 JSON。

    参数:
        json_string: JSON 字符串或包含 JSON 的文本
        indent: 缩进空格数

    返回: 格式化后的 JSON
    """
    import re

    # 尝试直接解析
    try:
        data = json.loads(json_string)
        return f"```json\n{json.dumps(data, ensure_ascii=False, indent=indent)}\n```"
    except json.JSONDecodeError:
        pass

    # 尝试提取 JSON 块
    json_match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', json_string)
    if json_match:
        try:
            data = json.loads(json_match.group(1))
            return f"```json\n{json.dumps(data, ensure_ascii=False, indent=indent)}\n```"
        except json.JSONDecodeError:
            pass

    # 尝试找花括号/方括号包裹的内容
    for pattern in [r'\{[\s\S]*\}', r'\[[\s\S]*\]']:
        match = re.search(pattern, json_string)
        if match:
            try:
                data = json.loads(match.group(0))
                return f"```json\n{json.dumps(data, ensure_ascii=False, indent=indent)}\n```"
            except json.JSONDecodeError:
                continue

    return "❌ 无法解析为有效 JSON"
