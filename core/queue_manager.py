"""弹幕队列管理器。控制弹幕密度，按时间均匀分发给渲染引擎。"""

import threading
import time
from collections import deque
from typing import Callable, Optional

from api.base import DanmakuItem


class QueueManager:
    """弹幕队列管理，控制分发速率避免瞬间涌入过多弹幕。"""

    # 每秒最多分发的弹幕数
    MAX_PER_SECOND = 15

    def __init__(self):
        self._queue: deque[DanmakuItem] = deque()
        self._callback: Optional[Callable[[DanmakuItem], None]] = None
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def set_callback(self, callback: Callable[[DanmakuItem], None]):
        """设置弹幕分发回调。"""
        self._callback = callback

    def push(self, item: DanmakuItem):
        """接收新弹幕，放入队列。"""
        with self._lock:
            # 队列过长时丢弃旧弹幕
            if len(self._queue) > 500:
                self._queue.popleft()
            self._queue.append(item)

    def start(self):
        """启动分发线程。"""
        self._running = True
        self._thread = threading.Thread(target=self._dispatch_loop, daemon=True)
        self._thread.start()

    def stop(self):
        """停止分发。"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=1)
            self._thread = None

    def _dispatch_loop(self):
        """分发循环：每秒从队列取弹幕分发。"""
        interval = 1.0 / self.MAX_PER_SECOND
        while self._running:
            item = None
            with self._lock:
                if self._queue:
                    item = self._queue.popleft()
            if item and self._callback:
                self._callback(item)
            time.sleep(interval)
