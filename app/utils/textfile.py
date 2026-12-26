"""文本文件读取工具：兼容 UTF-8 / GBK 编码。"""
from __future__ import annotations

from pathlib import Path


def read_text_auto(path) -> str:
    """读取文本文件：UTF-8（含 BOM）→ GBK → GB18030，最后容错解码。"""
    data = Path(path).read_bytes()
    for encoding in ("utf-8-sig", "gbk", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")
