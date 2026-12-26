"""账号数据模型与文本解析。"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Account:
    """一个账号：数字号码 + 科目（中文）。"""

    number: str
    subject: str

    def to_dict(self) -> dict:
        return {"number": self.number, "subject": self.subject}

    @classmethod
    def from_dict(cls, data: dict) -> "Account":
        return cls(
            number=str(data.get("number", "")),
            subject=str(data.get("subject", "")),
        )


def parse_accounts_text(text: str) -> list[Account]:
    """解析账号文本文件。

    规则（已与用户确认）：
    - 号码与科目之间用 **空格** 分隔，科目可含空格；
    - 多个账号之间用 **Tab** 分隔，也兼容「每行一个账号」；
    - 空行忽略。
    """
    accounts: list[Account] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        # 同一行内可能用 Tab 分隔多个账号
        for entry in line.split("\t"):
            entry = entry.strip()
            if not entry:
                continue
            # 按任意空白分割一次：前段为号码，余下为科目
            parts = entry.split(None, 1)
            if not parts:
                continue
            number = parts[0]
            subject = parts[1].strip() if len(parts) > 1 else ""
            accounts.append(Account(number=number, subject=subject))
    return accounts
