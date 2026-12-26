"""登录步骤模型。

Part 3：click_point / input_text / hotkey / wait
Part 4：click_image（模板匹配点击）/ click_color（颜色识别点击）
"""
from __future__ import annotations

from dataclasses import dataclass

STEP_TYPE_LABELS = {
    "click_point": "点击坐标",
    "input_text": "输入文本",
    "hotkey": "组合键",
    "wait": "等待",
    "click_image": "识别图片点击",
    "click_color": "识别颜色点击",
}


@dataclass
class Step:
    type: str = "click_point"
    x: int = 0
    y: int = 0
    text: str = ""
    keys: str = ""
    seconds: float = 1.0
    image: str = ""
    threshold: float = 0.8
    r: int = 255
    g: int = 0
    b: int = 0
    tolerance: int = 10

    def summary(self) -> str:
        if self.type == "click_point":
            return f"点击 ({self.x}, {self.y})"
        if self.type == "input_text":
            return f"输入「{self.text}」"
        if self.type == "hotkey":
            return f"组合键 {self.keys}"
        if self.type == "wait":
            return f"等待 {self.seconds:g} 秒"
        if self.type == "click_image":
            return f"识别图片「{self.image}」点击（≥{self.threshold:g}）"
        if self.type == "click_color":
            return f"识别颜色 RGB({self.r},{self.g},{self.b}) 点击"
        return self.type

    def to_dict(self) -> dict:
        return {
            "type": self.type,
            "x": int(self.x),
            "y": int(self.y),
            "text": self.text,
            "keys": self.keys,
            "seconds": float(self.seconds),
            "image": self.image,
            "threshold": float(self.threshold),
            "r": int(self.r),
            "g": int(self.g),
            "b": int(self.b),
            "tolerance": int(self.tolerance),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Step":
        return cls(
            type=str(data.get("type", "click_point")),
            x=int(data.get("x", 0)),
            y=int(data.get("y", 0)),
            text=str(data.get("text", "")),
            keys=str(data.get("keys", "")),
            seconds=float(data.get("seconds", 1.0)),
            image=str(data.get("image", "")),
            threshold=float(data.get("threshold", 0.8)),
            r=int(data.get("r", 255)),
            g=int(data.get("g", 0)),
            b=int(data.get("b", 0)),
            tolerance=int(data.get("tolerance", 10)),
        )
