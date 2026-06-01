"""统一弹幕接口和数据结构。"""

import asyncio
from dataclasses import dataclass
from typing import Callable, Optional


@dataclass
class DanmakuItem:
    """单条弹幕数据。"""

    content: str
    username: str = ""
    color: str = "#FFFFFF"
    platform: str = ""


class DanmakuClient:
    """弹幕客户端基类，提供统一的连接/断开/回调接口。"""

    def __init__(self):
        self._callback: Optional[Callable[[DanmakuItem], None]] = None
        self._running = False
        self._task: Optional[asyncio.Task] = None

    def on_danmaku(self, callback: Callable[[DanmakuItem], None]):
        """注册弹幕回调。"""
        self._callback = callback

    async def connect(self, platform: str, room_id: str):
        """连接到指定平台的直播间。"""
        raise NotImplementedError

    async def disconnect(self):
        """断开连接。"""
        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    def _emit(self, item: DanmakuItem):
        """发送弹幕到回调。"""
        if self._callback:
            self._callback(item)
