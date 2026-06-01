"""弹幕渲染引擎。在 QWidget 上用 QPainter 绘制滚动弹幕。"""

import random
from dataclasses import dataclass, field
from typing import Optional

from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath
from PySide6.QtWidgets import QWidget


@dataclass
class DanmakuText:
    """一条正在滚动的弹幕。"""

    content: str
    x: float = 0.0
    y: float = 0.0
    color: str = "#FFFFFF"
    font_size: int = 16
    opacity: float = 0.9
    width: float = 0.0  # 计算后填充


class DanmakuRenderer:
    """弹幕渲染引擎，管理弹幕生命周期和绘制。"""

    def __init__(self, widget: QWidget):
        self._widget = widget
        self._items: list[DanmakuText] = []
        self._track_height = 30  # 每条弹幕占用的垂直高度
        self._tracks: list[float] = []  # 每个轨道的"可用时间"（该轨道何时空闲）
        self._font_size = 16
        self._text_opacity = 0.9
        self._scroll_speed = 3  # 像素/帧
        self._text_color = "#FFFFFF"

        # 定时器驱动重绘
        self._timer = QTimer(widget)
        self._timer.timeout.connect(self._update)
        self._timer.start(16)  # ~60fps

    def set_font_size(self, size: int):
        self._font_size = size
        self._track_height = size + 8

    def set_text_opacity(self, opacity_percent: int):
        self._text_opacity = opacity_percent / 100.0

    def set_scroll_speed(self, speed: int):
        """速度 1-10。"""
        self._scroll_speed = max(1, min(10, speed))

    def set_text_color(self, color: str):
        """设置默认文字颜色。"""
        self._text_color = color

    def add_danmaku(self, content: str, color: str = "#FFFFFF"):
        """添加一条新弹幕。"""
        font = QFont("Microsoft YaHei", self._font_size)
        metrics = QFontMetrics(font)
        text_width = metrics.horizontalAdvance(content)

        # 分配轨道
        widget_width = self._widget.width()
        track_y = self._assign_track(text_width, widget_width)

        # 轨道已满，丢弃这条弹幕
        if track_y < 0:
            return

        # 确定颜色：如果用户选了彩虹色，给每条弹幕随机一个鲜艳颜色
        if color == "rainbow" or (color == "#FFFFFF" and self._text_color == "rainbow"):
            color = random.choice([
                "#FF0000", "#FF7F00", "#FFFF00", "#00FF00",
                "#00BFFF", "#8B00FF", "#FF69B4",
            ])

        item = DanmakuText(
            content=content,
            x=float(widget_width),
            y=track_y,
            color=color if color != "#FFFFFF" else self._text_color,
            font_size=self._font_size,
            opacity=self._text_opacity,
            width=float(text_width),
        )
        self._items.append(item)

    def _assign_track(self, text_width: float, widget_width: float) -> float:
        """分配一个不与现有弹幕冲突的轨道。"""
        import time
        now = time.time()

        # 计算弹幕滚出屏幕需要的时间（秒）
        # 总距离 = 屏幕宽度 + 弹幕宽度
        travel_distance = widget_width + text_width
        # 每帧移动 _scroll_speed 像素，60fps
        travel_time = travel_distance / (self._scroll_speed * 60)
        # 加上一点缓冲时间
        required_time = travel_time + 0.2

        # 可用区域：顶部和底部各留半个字体高度的边距
        padding = self._font_size * 0.5
        max_y = self._widget.height() - padding

        # 找到最上方可用的轨道
        for i in range(len(self._tracks)):
            if self._tracks[i] <= now:
                y = padding + i * self._track_height
                # 轨道超出窗口底部，跳过（后续会触发清理）
                if y + self._font_size > max_y:
                    break
                self._tracks[i] = now + required_time
                return y

        # 所有轨道都被占用，分配新轨道
        idx = len(self._tracks)
        y = padding + idx * self._track_height
        # 轨道超出窗口底部，不分配新弹幕
        if y + self._font_size > max_y:
            return -9999  # 放在屏幕外，会被 _update 清理
        self._tracks.append(now + required_time)
        return y

    def _update(self):
        """每帧更新弹幕位置。"""
        # 移除已滚出屏幕的弹幕
        self._items = [item for item in self._items if item.x + item.width > -50]

        # 更新位置
        for item in self._items:
            item.x -= self._scroll_speed

        self._widget.update()

    def paint(self, painter: QPainter):
        """在 paintEvent 中调用，绘制所有弹幕。"""
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        for item in self._items:
            color = QColor(item.color)
            color.setAlphaF(item.opacity)
            painter.setPen(color)

            font = QFont("Microsoft YaHei", item.font_size)
            painter.setFont(font)

            painter.drawText(int(item.x), int(item.y + item.font_size), item.content)
