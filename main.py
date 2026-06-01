"""弹幕桌面覆盖层 — 程序入口。"""

import asyncio
import sys
import threading
from typing import Optional

from PySide6.QtCore import Qt, QObject, QRect, QThread, Signal, Slot
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QPushButton,
    QRadioButton,
    QStyle,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from api.base import DanmakuClient, DanmakuItem
from api.bilibili import BilibiliDanmakuClient
from api.douyu import DouyuDanmakuClient
from config.settings import Settings
from core.danmaku_window import DanmakuWindow
from core.queue_manager import QueueManager
from core.settings_window import SettingsWindow
from styles.theme_manager import ThemeManager


class WorkerSignals(QObject):
    """跨线程信号。"""

    danmaku_received = Signal(str, str)  # content, color


class AsyncWorker(QThread):
    """在后台线程运行 asyncio 事件循环。"""

    def __init__(self, client: DanmakuClient, platform: str, room_id: str):
        super().__init__()
        self._client = client
        self._platform = platform
        self._room_id = room_id
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def run(self):
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        try:
            print(f"[线程] 开始连接 {self._platform} 房间 {self._room_id}")
            self._loop.run_until_complete(self._client.connect(self._platform, self._room_id))
        except Exception as e:
            print(f"连接出错: {e}")
        finally:
            self._loop.close()

    def stop(self):
        """停止 asyncio 事件循环并断开客户端连接。"""
        if self._loop and self._loop.is_running():
            # 先断开客户端连接（关闭 WebSocket）
            asyncio.run_coroutine_threadsafe(self._client.disconnect(), self._loop)
            # 然后停止事件循环
            self._loop.call_soon_threadsafe(self._loop.stop)


class MainWindow(QMainWindow):
    """主控制窗口。"""

    def __init__(self):
        super().__init__()
        self._settings = Settings()
        self._client: Optional[DanmakuClient] = None
        self._worker: Optional[AsyncWorker] = None
        self._queue = QueueManager()
        self._signals = WorkerSignals()
        self._connected_confirmed = False

        self.setWindowTitle("DanOverlay")
        self.setMinimumSize(350, 320)

        # 恢复窗口位置和大小
        state = self._settings.load_window_state()
        self.setGeometry(QRect(state["x"], state["y"], state["width"], state["height"]))

        # 创建弹幕窗口
        self._danmaku_win = DanmakuWindow(self._settings)

        # 创建设置窗口
        self._settings_win = SettingsWindow(self._settings)
        self._settings_win.connect_requested.connect(self._connect_from_settings)
        self._settings_win.disconnect_requested.connect(self._disconnect)
        self._settings_win.settings_changed.connect(self._on_settings_changed)

        # 连接队列回调到渲染线程
        self._queue.set_callback(self._on_danmaku_dispatched)

        # 连接信号到 GUI 线程
        self._signals.danmaku_received.connect(self._add_danmaku)

        self._init_ui()
        self._init_tray_icon()

    def _init_ui(self):
        """初始化控制界面。"""
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        # 标题
        title = QLabel("DanOverlay")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #0096ff;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # 平台选择
        platform_group = QGroupBox("平台")
        platform_layout = QHBoxLayout()
        self._bilibili_radio = QRadioButton("B站")
        self._douyu_radio = QRadioButton("斗鱼")
        saved_platform = self._settings.get("platform", "bilibili")
        if saved_platform == "douyu":
            self._douyu_radio.setChecked(True)
        else:
            self._bilibili_radio.setChecked(True)
        self._platform_group = QButtonGroup(self)
        self._platform_group.addButton(self._bilibili_radio, 0)
        self._platform_group.addButton(self._douyu_radio, 1)
        platform_layout.addWidget(self._bilibili_radio)
        platform_layout.addWidget(self._douyu_radio)
        platform_group.setLayout(platform_layout)
        layout.addWidget(platform_group)

        # 房间号输入
        room_layout = QFormLayout()
        self._room_input = QLineEdit()
        self._room_input.setPlaceholderText("输入 B站房间号或直播间 URL")
        saved_room = self._settings.get("room_id", "")
        if saved_room:
            self._room_input.setText(saved_room)
        room_layout.addRow("房间号:", self._room_input)
        layout.addLayout(room_layout)

        # 连接按钮和状态
        conn_layout = QHBoxLayout()
        self._connect_btn = QPushButton("连接")
        self._connect_btn.setMinimumHeight(36)
        self._connect_btn.clicked.connect(self._on_main_connect_clicked)
        conn_layout.addWidget(self._connect_btn)

        self._status_label = QLabel("● 未连接")
        self._status_label.setStyleSheet("color: #ff5f57; font-weight: bold;")
        conn_layout.addWidget(self._status_label)
        conn_layout.addStretch()
        layout.addLayout(conn_layout)

        # 按钮区域
        btn_layout = QVBoxLayout()
        btn_layout.setSpacing(10)

        # 显示弹幕窗口按钮
        self._show_btn = QPushButton("显示弹幕窗口")
        self._show_btn.setMinimumHeight(36)
        self._show_btn.clicked.connect(self._toggle_danmaku_window)
        btn_layout.addWidget(self._show_btn)

        # 锁定/解锁按钮
        self._lock_btn = QPushButton("锁定弹幕窗口")
        self._lock_btn.setMinimumHeight(36)
        self._lock_btn.clicked.connect(self._toggle_lock)
        btn_layout.addWidget(self._lock_btn)

        # 设置按钮
        self._settings_btn = QPushButton("设置")
        self._settings_btn.setMinimumHeight(36)
        self._settings_btn.clicked.connect(self._toggle_settings_window)
        btn_layout.addWidget(self._settings_btn)

        layout.addLayout(btn_layout)
        layout.addStretch()

    def _init_tray_icon(self):
        """初始化系统托盘图标。"""
        # 创建托盘图标（使用系统标准图标）
        self._tray_icon = QSystemTrayIcon(self)
        # 使用系统标准图标
        self._tray_icon.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
        )
        self._tray_icon.setToolTip("DanOverlay")

        # 创建托盘菜单
        tray_menu = QMenu()

        # 显示主窗口
        show_action = QAction("显示主窗口", self)
        show_action.triggered.connect(self._show_from_tray)
        tray_menu.addAction(show_action)

        # 显示/隐藏弹幕窗口
        self._tray_danmaku_action = QAction("显示弹幕窗口", self)
        self._tray_danmaku_action.triggered.connect(self._toggle_danmaku_window)
        tray_menu.addAction(self._tray_danmaku_action)

        # 显示/隐藏设置窗口
        tray_settings_action = QAction("设置", self)
        tray_settings_action.triggered.connect(self._toggle_settings_window)
        tray_menu.addAction(tray_settings_action)

        # 断开连接
        tray_disconnect_action = QAction("断开连接", self)
        tray_disconnect_action.triggered.connect(self._disconnect)
        tray_menu.addAction(tray_disconnect_action)

        tray_menu.addSeparator()

        # 退出
        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self._quit_from_tray)
        tray_menu.addAction(quit_action)

        self._tray_icon.setContextMenu(tray_menu)

        # 点击托盘图标显示主窗口
        self._tray_icon.activated.connect(self._on_tray_activated)

        # 显示托盘图标
        self._tray_icon.show()

    def _on_tray_activated(self, reason):
        """托盘图标被点击。"""
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._show_from_tray()

    def _show_from_tray(self):
        """从托盘恢复显示主窗口。"""
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def _quit_from_tray(self):
        """从托盘退出程序。"""
        self._tray_icon.hide()
        self.close()

    def _extract_room_id(self, text: str) -> str:
        """从输入中提取房间号，支持 URL 和纯数字。"""
        text = text.strip()
        if text.isdigit():
            return text
        # 尝试从 URL 提取
        for part in text.split("/"):
            if part.isdigit():
                return part
        return text

    @Slot()
    def _toggle_connection(self):
        """连接/断开按钮。"""
        if self._client and self._worker:
            self._disconnect()
        else:
            platform = self._settings.get("platform", "bilibili")
            self._connect(platform)

    def _on_main_connect_clicked(self):
        """主窗口连接按钮点击。"""
        if self._client and self._worker:
            self._disconnect()
        else:
            platform = "bilibili" if self._bilibili_radio.isChecked() else "douyu"
            room_id = self._room_input.text().strip()
            if room_id:
                self._settings.set("platform", platform)
                self._settings.set("room_id", room_id)
                self._connect(platform)

    def _connect(self, platform: str = "bilibili"):
        """建立连接。"""
        room_text = self._settings.get("room_id", "").strip()
        if not room_text:
            return

        room_id = self._extract_room_id(room_text)
        self._settings.set("platform", platform)

        if platform == "douyu":
            self._client = DouyuDanmakuClient()
        else:
            self._client = BilibiliDanmakuClient()
        self._client.on_danmaku(self._on_danmaku)

        self._queue.start()

        self._worker = AsyncWorker(self._client, platform, room_id)
        self._worker.start()

        self._connected_confirmed = False
        self._update_status("connecting")
        self._settings_win.set_connection_status("connecting")
        self._danmaku_win.show()

    def _disconnect(self):
        """断开连接。"""
        self._queue.stop()
        if self._worker:
            self._worker.stop()
            self._worker.wait(2000)
            self._worker = None
        if self._client:
            self._client = None
        self._settings_win.set_connection_status("disconnected")
        self._update_status("disconnected")

    def _on_danmaku(self, item: DanmakuItem):
        """API 线程收到弹幕，推入队列。"""
        # 收到第一条弹幕时更新状态
        if not self._connected_confirmed:
            self._connected_confirmed = True
            self._settings_win.set_connection_status("connected")
            self._update_status("connected")
        self._queue.push(item)

    def _on_danmaku_dispatched(self, item: DanmakuItem):
        """队列分发线程推送弹幕，通过信号传递到 GUI 线程。"""
        self._signals.danmaku_received.emit(item.content, item.color)

    @Slot(str, str)
    def _add_danmaku(self, content: str, color: str):
        """GUI 线程添加弹幕到渲染器。"""
        self._danmaku_win.renderer.add_danmaku(content, color)

    def _update_status(self, status: str):
        """更新主窗口状态显示。"""
        status_map = {
            "connected": ("● 已连接", "#28c840"),
            "connecting": ("● 连接中...", "#ffaa00"),
            "disconnected": ("● 未连接", "#ff5f57"),
        }
        text, color = status_map.get(status, ("● 未连接", "#ff5f57"))
        self._status_label.setText(text)
        self._status_label.setStyleSheet(f"color: {color}; font-weight: bold;")
        # 同步连接按钮文字
        if status == "disconnected":
            self._connect_btn.setText("连接")
        else:
            self._connect_btn.setText("断开")

    @Slot()
    def _toggle_danmaku_window(self):
        """显示/隐藏弹幕窗口。"""
        if self._danmaku_win.isVisible():
            self._danmaku_win.hide()
            self._show_btn.setText("显示弹幕窗口")
        else:
            self._danmaku_win.show()
            self._show_btn.setText("隐藏弹幕窗口")

    @Slot()
    def _toggle_lock(self):
        """锁定/解锁弹幕窗口。"""
        self._danmaku_win.toggle_lock()
        if self._danmaku_win._locked:
            self._lock_btn.setText("解锁弹幕窗口")
        else:
            self._lock_btn.setText("锁定弹幕窗口")

    @Slot()
    def _toggle_settings_window(self):
        """显示/隐藏设置窗口。"""
        if self._settings_win.isVisible():
            self._settings_win.hide()
        else:
            self._settings_win.show()

    @Slot(str, str)
    def _connect_from_settings(self, platform: str, room_id: str):
        """从设置窗口发起连接。"""
        self._settings.set("room_id", room_id)
        # 同步主窗口控件
        self._room_input.setText(room_id)
        if platform == "douyu":
            self._douyu_radio.setChecked(True)
        else:
            self._bilibili_radio.setChecked(True)
        self._connect(platform)

    @Slot()
    def _on_settings_changed(self):
        """设置变更时更新渲染器。"""
        self._danmaku_win.renderer.set_font_size(self._settings.get("font_size", 16))
        self._danmaku_win.renderer.set_text_opacity(self._settings.get("text_opacity", 90))
        self._danmaku_win.renderer.set_scroll_speed(self._settings.get("scroll_speed", 5))
        self._danmaku_win.renderer.set_text_color(self._settings.get("text_color", "#FFFFFF"))

    def changeEvent(self, event):
        """窗口状态改变时处理最小化到托盘。"""
        if event.type() == event.Type.WindowStateChange:
            if self.isMinimized() and self._settings.get("minimize_to_tray", True):
                # 最小化时隐藏到托盘
                self.hide()
                self._tray_icon.showMessage(
                    "DanOverlay",
                    "程序已最小化到系统托盘",
                    QSystemTrayIcon.MessageIcon.Information,
                    1000,
                )
        super().changeEvent(event)

    def closeEvent(self, event):
        """关闭程序前保存窗口状态并清理。"""
        # 保存窗口位置和大小
        geom = self.geometry()
        self._settings.save_window_state({
            "x": geom.x(),
            "y": geom.y(),
            "width": geom.width(),
            "height": geom.height(),
        })
        self._disconnect()
        self._danmaku_win.close()
        self._settings_win.close()
        self._tray_icon.hide()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    # 应用暗色主题
    ThemeManager.get_instance().apply_dark_theme()

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
