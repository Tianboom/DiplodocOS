"""北京时间工具：独立于系统时区，始终按 UTC+8 计算。"""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

BEIJING_TZ = ZoneInfo("Asia/Shanghai")


def beijing_now() -> datetime:
    """返回当前北京时间（带时区信息）。"""
    return datetime.now(BEIJING_TZ)


def beijing_now_str(fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    """返回格式化后的当前北京时间字符串。"""
    return beijing_now().strftime(fmt)
