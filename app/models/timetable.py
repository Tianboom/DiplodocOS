"""课程表模型：星期/临时列 × 9 节课，每格含科目、时间、特殊启用。"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from uuid import uuid4

WEEKDAY_NAMES = [
    "星期一", "星期二", "星期三", "星期四", "星期五", "星期六A", "星期六B",
]

# 上午 5 节（7:58 起每 50 分钟），下午 4 节（14:18 起每 50 分钟；第 7~9 节为 15:13/16:03/16:53）
MORNING_TIMES = ["07:58", "08:48", "09:38", "10:28", "11:18"]
AFTERNOON_TIMES = ["14:18", "15:13", "16:03", "16:53"]
PERIOD_TIMES = MORNING_TIMES + AFTERNOON_TIMES
PERIOD_COUNT = len(PERIOD_TIMES)


@dataclass
class TimetableCell:
    subject: str = ""
    time: str = PERIOD_TIMES[0]
    enabled: bool = True  # 特殊启用（本格开关）

    def to_dict(self) -> dict:
        return {"subject": self.subject, "time": self.time, "enabled": self.enabled}

    @classmethod
    def from_dict(cls, data: dict) -> "TimetableCell":
        return cls(
            subject=str(data.get("subject", "")),
            time=str(data.get("time", PERIOD_TIMES[0])),
            enabled=bool(data.get("enabled", True)),
        )


@dataclass
class TimetableColumn:
    id: str
    name: str
    weekday: int  # 0=星期一 ... 6=星期日；-1=每天（临时列可选）
    enabled: bool = True
    is_temp: bool = False
    cells: list[TimetableCell] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "weekday": self.weekday,
            "enabled": self.enabled,
            "is_temp": self.is_temp,
            "cells": [cell.to_dict() for cell in self.cells],
        }

    @classmethod
    def from_dict(cls, data: dict, period_times: list[str] | None = None) -> "TimetableColumn":
        times = period_times or PERIOD_TIMES
        cells = [TimetableCell.from_dict(entry) for entry in data.get("cells", [])]
        while len(cells) < PERIOD_COUNT:
            cells.append(TimetableCell(time=times[len(cells)]))
        return cls(
            id=str(data.get("id", uuid4().hex)),
            name=str(data.get("name", "未命名")),
            weekday=int(data.get("weekday", 0)),
            enabled=bool(data.get("enabled", True)),
            is_temp=bool(data.get("is_temp", False)),
            cells=cells[:PERIOD_COUNT],
        )


def _make_cells() -> list[TimetableCell]:
    return [
        TimetableCell(subject="", time=PERIOD_TIMES[index], enabled=True)
        for index in range(PERIOD_COUNT)
    ]


def default_columns() -> list[TimetableColumn]:
    """默认：星期一～星期日 + 一个“临时1”列。"""
    columns: list[TimetableColumn] = []
    for index, name in enumerate(WEEKDAY_NAMES):
        columns.append(
            TimetableColumn(
                id=f"day{index}",
                name=name,
                weekday=index,
                enabled=True,
                is_temp=False,
                cells=_make_cells(),
            )
        )
    columns.append(
        TimetableColumn(
            id=f"temp_{uuid4().hex[:8]}",
            name="临时1",
            weekday=-1,
            enabled=True,
            is_temp=True,
            cells=_make_cells(),
        )
    )
    return columns


@dataclass
class TriggerDef:
    """调度器使用的触发定义。"""

    key: str
    weekday: int  # -1=每天
    time: str
    subject: str
    label: str


_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

WEEKDAY_ALIASES = {
    "星期一": 0, "周一": 0, "礼拜一": 0, "1": 0,
    "星期二": 1, "周二": 1, "礼拜二": 1, "2": 1,
    "星期三": 2, "周三": 2, "礼拜三": 2, "3": 2,
    "星期四": 3, "周四": 3, "礼拜四": 3, "4": 3,
    "星期五": 4, "周五": 4, "礼拜五": 4, "5": 4,
    "星期六A": 5, "星期六": 5, "周六A": 5, "周六": 5, "礼拜六": 5, "6": 5,
    "星期六B": 6, "星期天": 6, "星期日": 6, "周六B": 6, "周日": 6, "周天": 6, "7": 6,
}


def is_valid_time(value: str) -> bool:
    return bool(_TIME_RE.match(value))


@dataclass
class ParsedTimetableCell:
    weekday: int   # 0=星期一 ... 6=星期日
    period: int    # 0-based（第1节=0）
    subject: str
    time: str      # "" 表示使用该节默认时间
    enabled: bool


_EMPTY_TOKENS = {"空白", "-", "—", "…"}


def _is_empty_subject(token: str) -> bool:
    """判断 token 是否表示“空出该节”。"""
    if not token:
        return True
    if token in _EMPTY_TOKENS:
        return True
    if all(ch == "." for ch in token):  # ... / .... 之类
        return True
    return False


def _parse_period_token(token: str) -> int | None:
    """把“1 / 第1节 / 第1”解析为 1~9；否则返回 None。"""
    text = token.strip()
    if text.startswith("第"):
        text = text[1:]
    if text.endswith("节"):
        text = text[:-1]
    if text.isdigit():
        value = int(text)
        if 1 <= value <= PERIOD_COUNT:
            return value
    return None


def parse_timetable_text(text: str) -> tuple[list[ParsedTimetableCell], list[str]]:
    """解析课程表 txt，兼容两种写法。

    1) 按行（新格式，推荐）：
         星期 科目1 科目2 ... 科目9
       例：星期一 数学 语文 空白 化学
       「空白」（或 - / ...）表示该节没课；不足 9 个的后面为空。
       时间用该节默认时间，启用默认开。

    2) 按格（旧格式）：
         星期 节次 科目 [时间] [启用]
       例：星期一 1 数学 08:00 1

    返回 (有效格子列表, 错误信息列表)。
    """
    entries: list[ParsedTimetableCell] = []
    errors: list[str] = []

    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        weekday = WEEKDAY_ALIASES.get(parts[0])
        if weekday is None:
            errors.append(f"第{lineno}行：无法识别的星期：{parts[0]}")
            continue
        rest = parts[1:]
        if not rest:
            errors.append(f"第{lineno}行：缺少科目")
            continue

        # 第二列若是节次（1~9 / 第1节），按「按格」格式处理
        period = _parse_period_token(rest[0])
        if period is not None:
            if len(rest) < 2:
                errors.append(f"第{lineno}行：按格格式缺少科目")
                continue
            subject = rest[1]
            if _is_empty_subject(subject):
                continue
            time_value = rest[2] if len(rest) > 2 else ""
            if time_value and not is_valid_time(time_value):
                errors.append(f"第{lineno}行：时间格式应为 HH:MM：{time_value}")
                continue
            enabled = True
            if len(rest) > 3:
                token = rest[3]
                if token in ("0", "否", "false", "False"):
                    enabled = False
                elif token in ("1", "是", "true", "True"):
                    enabled = True
                else:
                    errors.append(f"第{lineno}行：启用应为 1/0 或 是/否：{token}")
                    continue
            entries.append(
                ParsedTimetableCell(
                    weekday=weekday,
                    period=period - 1,
                    subject=subject,
                    time=time_value,
                    enabled=enabled,
                )
            )
            continue

        # 否则按「按行」格式：第1~9节的科目按顺序排列
        for index, token in enumerate(rest):
            if index >= PERIOD_COUNT:
                errors.append(f"第{lineno}行：超过 {PERIOD_COUNT} 个科目，多余部分已忽略")
                break
            if _is_empty_subject(token):
                continue
            entries.append(
                ParsedTimetableCell(
                    weekday=weekday,
                    period=index,
                    subject=token,
                    time="",
                    enabled=True,
                )
            )

    return entries, errors
