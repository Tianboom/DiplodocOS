"""屏幕识别：截屏 + 图像模板匹配 + 颜色识别。

坐标一律使用「物理像素」（DPI 感知进程内 mss 截取的就是物理分辨率），
与 pyautogui 点击坐标一致，可适配 125% 缩放。
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

import cv2
import mss
import numpy as np


@dataclass
class MatchResult:
    x: int
    y: int
    score: float = 1.0


class Vision:
    def __init__(self, templates_dir, log=None):
        self.templates_dir = Path(templates_dir)
        self._log = log or (lambda message: None)

    # ---------- 截屏 ----------
    def grab_screen(self) -> np.ndarray:
        with mss.mss() as sct:
            monitor = sct.monitors[1]  # 主显示器
            shot = np.array(sct.grab(monitor))  # BGRA
        return cv2.cvtColor(shot, cv2.COLOR_BGRA2BGR)

    # ---------- 模板匹配 ----------
    def find_template(
        self,
        image_name: str,
        threshold: float = 0.8,
        grayscale: bool = True,
    ) -> Optional[MatchResult]:
        if not image_name:
            return None
        path = self.templates_dir / image_name
        if not path.exists():
            raise FileNotFoundError(f"模板文件不存在：{path}")
        template = self._imread(path)
        screen = self.grab_screen()
        return self._match_template(screen, template, threshold, grayscale)

    def _match_template(
        self,
        screen: np.ndarray,
        template: np.ndarray,
        threshold: float = 0.8,
        grayscale: bool = True,
    ) -> Optional[MatchResult]:
        th, tw = template.shape[:2]
        if th > screen.shape[0] or tw > screen.shape[1]:
            raise ValueError("模板尺寸大于屏幕")
        if grayscale:
            screen_for_match = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
            template_for_match = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
        else:
            screen_for_match = screen
            template_for_match = template
        result = cv2.matchTemplate(
            screen_for_match, template_for_match, cv2.TM_CCOEFF_NORMED
        )
        _, max_val, _, max_loc = cv2.minMaxLoc(result)
        if max_val < threshold:
            self._log(f"模板匹配未达阈值（{max_val:.3f} < {threshold}）")
            return None
        center_x = int(max_loc[0] + tw // 2)
        center_y = int(max_loc[1] + th // 2)
        self._log(
            f"模板匹配成功：位置=({center_x}, {center_y}) 得分={max_val:.3f}"
        )
        return MatchResult(x=center_x, y=center_y, score=float(max_val))

    # ---------- 颜色识别 ----------
    def find_color(
        self,
        rgb: Tuple[int, int, int],
        tolerance: int = 10,
        region: Optional[Tuple[int, int, int, int]] = None,
    ) -> Optional[MatchResult]:
        screen = self.grab_screen()
        return self._find_color_in(screen, rgb, tolerance, region)

    def _find_color_in(
        self,
        screen: np.ndarray,
        rgb: Tuple[int, int, int],
        tolerance: int = 10,
        region: Optional[Tuple[int, int, int, int]] = None,
    ) -> Optional[MatchResult]:
        # inRange 作用于 BGR 图像，因此把 RGB 转成 BGR 上下界
        bgr = (int(rgb[2]), int(rgb[1]), int(rgb[0]))
        lower = np.array([max(0, c - tolerance) for c in bgr], dtype=np.uint8)
        upper = np.array([min(255, c + tolerance) for c in bgr], dtype=np.uint8)
        mask = cv2.inRange(screen, lower, upper)

        offset_x = offset_y = 0
        if region is not None:
            rx, ry, rw, rh = region
            mask = mask[ry:ry + rh, rx:rx + rw]
            offset_x, offset_y = rx, ry

        if not np.any(mask):
            self._log(f"颜色识别未命中：RGB{rgb} 容差={tolerance}")
            return None

        num, _labels, stats, centroids = cv2.connectedComponentsWithStats(
            mask, connectivity=8
        )
        if num <= 1:
            self._log(f"颜色识别未命中：RGB{rgb}")
            return None

        areas = stats[1:, cv2.CC_STAT_AREA]
        index = int(np.argmax(areas)) + 1
        center_x = int(centroids[index][0]) + offset_x
        center_y = int(centroids[index][1]) + offset_y
        self._log(
            f"颜色识别成功：RGB{rgb} 位置=({center_x}, {center_y}) "
            f"面积={int(areas[index - 1])}"
        )
        return MatchResult(x=center_x, y=center_y)

    # ---------- 工具 ----------
    @staticmethod
    def _imread(path: Path) -> np.ndarray:
        data = np.fromfile(str(path), dtype=np.uint8)
        image = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"无法读取图片：{path}")
        return image
