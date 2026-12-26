"""IF 条件模型。"""
from __future__ import annotations

from dataclasses import dataclass

CONDITION_LABELS = {
    "image_exists": "图片存在",
    "color_exists": "颜色存在",
    "always_true": "总是成立",
}


@dataclass
class Condition:
    kind: str = "image_exists"
    image: str = ""
    threshold: float = 0.8
    r: int = 255
    g: int = 0
    b: int = 0
    tolerance: int = 10

    def label(self) -> str:
        if self.kind == "image_exists":
            return f"图片存在：{self.image or '(未选)'}（≥{self.threshold:g}）"
        if self.kind == "color_exists":
            return f"颜色存在：RGB({self.r},{self.g},{self.b}) 容差{self.tolerance}"
        if self.kind == "always_true":
            return "总是成立"
        return self.kind

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "image": self.image,
            "threshold": float(self.threshold),
            "r": int(self.r),
            "g": int(self.g),
            "b": int(self.b),
            "tolerance": int(self.tolerance),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Condition":
        return cls(
            kind=str(data.get("kind", "image_exists")),
            image=str(data.get("image", "")),
            threshold=float(data.get("threshold", 0.8)),
            r=int(data.get("r", 255)),
            g=int(data.get("g", 0)),
            b=int(data.get("b", 0)),
            tolerance=int(data.get("tolerance", 10)),
        )
