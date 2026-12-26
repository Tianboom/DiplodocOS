"""组合键文本规范化工具。

不同库对按键的命名不一致：
- 用户输入可能是 `win + D`、`Ctrl+V` 等任意大小写；
- pynput 在 Windows 上把 Win 键记为 `cmd` / `cmd_l` / `cmd_r`；
- pyautogui 只认 `win` / `winleft` / `winright`，且单字符大写会被当成带 Shift 的字符。

统一在这里转换为 pyautogui 可用的按键名列表。
"""
from __future__ import annotations

_ALIASES = {
    # Windows 键
    "cmd": "win",
    "cmd_l": "win",
    "cmd_r": "win",
    "command": "win",
    "meta": "win",
    "meta_l": "win",
    "meta_r": "win",
    "super": "win",
    "super_l": "win",
    "super_r": "win",
    "windows": "win",
    "lwin": "winleft",
    "win_l": "winleft",
    "rwin": "winright",
    "win_r": "winright",
    # 其它常见别名
    "control": "ctrl",
    "ctl": "ctrl",
    "ctrl_l": "ctrl",
    "ctrl_r": "ctrl",
    "shift_l": "shift",
    "shift_r": "shift",
    "alt_l": "alt",
    "alt_r": "alt",
    "option": "alt",
    "opt": "alt",
}


def parse_hotkey(keys: str) -> list[str]:
    """解析并规范化组合键，返回 pyautogui 可用的按键名列表。"""
    if not keys:
        return []
    parts = [part.strip().lower() for part in keys.replace(" ", "+").split("+")]
    result: list[str] = []
    for part in parts:
        if not part:
            continue
        result.append(_ALIASES.get(part, part))
    return result


def normalize_hotkey(keys: str) -> str:
    """规范化组合键文本，例如 cmd+d / Win + D → win+d。"""
    return "+".join(parse_hotkey(keys))
