"""弹幕覆盖窗口。透明置顶窗口，显示滚动弹幕。"""

import sys

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QCursor, QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QWidget

from config.settings import Settings
from core.renderer import DanmakuRenderer

# 边缘检测阈值（像素）
EDGE_THRESHOLD = 8

# Windows 原生消息常量
if sys.platform == "win32":
    import ctypes
    import ctypes.wintypes

    WM_NCHITTEST = 0x0084
    HTCLIENT = 1

    class _NativeMSG(ctypes.Structure):
        _fields_ = [
            ("hwnd", ctypes.wintypes.HWND),
            ("message", ctypes.wintypes.UINT),
            ("wParam", ctypes.wintypes.WPARAM),
            ("lParam", ctypes.wintypes.LPARAM),
            ("time", ctypes.wintypes.DWORD),
            ("pt", ctypes.wintypes.POINT),
        ]


class DanmakuWindow(QWidget):
    """弹幕桌面覆盖窗口。"""

    def __init__(self, settings: Settings):
        super().__init__()
        self._settings = settings
        self._locked = False  # True=锁定模式（鼠标穿透），False=调整模式
        self._drag_pos = None  # 拖拽时记录鼠标偏移
        self._resize_edge = None  # 缩放时记录边缘方向
        self._resize_start_pos = None  # 缩放时记录鼠标起始位置
        self._resize_start_geo = None  # 缩放时记录窗口起始几何信息

        self._init_window()
        self._restore_state()

        self._renderer = DanmakuRenderer(self)

    def _get_resize_edge(self, pos):
        """检测鼠标位置在哪个边缘，返回边缘方向。"""
        rect = self.rect()
        x, y = pos.x(), pos.y()
        w, h = rect.width(), rect.height()

        # 判断是否在边缘区域
        on_left = x < EDGE_THRESHOLD
        on_right = x > w - EDGE_THRESHOLD
        on_top = y < EDGE_THRESHOLD
        on_bottom = y > h - EDGE_THRESHOLD

        # 组合方向（四角优先）
        if on_top and on_left:
            return Qt.Edge.TopEdge | Qt.Edge.LeftEdge
        elif on_top and on_right:
            return Qt.Edge.TopEdge | Qt.Edge.RightEdge
        elif on_bottom and on_left:
            return Qt.Edge.BottomEdge | Qt.Edge.LeftEdge
        elif on_bottom and on_right:
            return Qt.Edge.BottomEdge | Qt.Edge.RightEdge
        elif on_top:
            return Qt.Edge.TopEdge
        elif on_bottom:
            return Qt.Edge.BottomEdge
        elif on_left:
            return Qt.Edge.LeftEdge
        elif on_right:
            return Qt.Edge.RightEdge
        return None

    def _get_resize_cursor(self, edge):
        """根据边缘方向返回对应的鼠标光标。"""
        if edge is None:
            return Qt.CursorShape.ArrowCursor

        # 四角
        if edge == (Qt.Edge.TopEdge | Qt.Edge.LeftEdge):
            return Qt.CursorShape.SizeFDiagCursor
        elif edge == (Qt.Edge.TopEdge | Qt.Edge.RightEdge):
            return Qt.CursorShape.SizeBDiagCursor
        elif edge == (Qt.Edge.BottomEdge | Qt.Edge.LeftEdge):
            return Qt.CursorShape.SizeBDiagCursor
        elif edge == (Qt.Edge.BottomEdge | Qt.Edge.RightEdge):
            return Qt.CursorShape.SizeFDiagCursor
        # 四边
        elif edge == Qt.Edge.TopEdge or edge == Qt.Edge.BottomEdge:
            return Qt.CursorShape.SizeVerCursor
        elif edge == Qt.Edge.LeftEdge or edge == Qt.Edge.RightEdge:
            return Qt.CursorShape.SizeHorCursor
        return Qt.CursorShape.ArrowCursor

    def _init_window(self):
        """初始化窗口属性。"""
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool  # 不在任务栏显示
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setAttribute(Qt.WidgetAttribute.WA_MouseTracking, True)
        self.setWindowTitle("DanOverlay")
        self.setMinimumSize(200, 100)

    def _restore_state(self):
        """从配置恢复窗口位置和大小。"""
        state = self._settings.load_window_state()
        self.setGeometry(state["x"], state["y"], state["width"], state["height"])

    def _save_state(self):
        """保存窗口位置和大小。"""
        geo = self.geometry()
        self._settings.save_window_state({
            "x": geo.x(),
            "y": geo.y(),
            "width": geo.width(),
            "height": geo.height(),
        })

    def toggle_lock(self):
        """切换锁定/调整模式。"""
        # 先保存几何信息（setWindowFlags 会重置）
        geo = self.geometry()
        self._locked = not self._locked

        if self._locked:
            # 锁定：使用 WindowTransparentForInput 实现鼠标穿透
            self.hide()
            self.setWindowFlags(
                Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
                | Qt.WindowType.Tool
                | Qt.WindowType.WindowTransparentForInput
            )
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.setGeometry(geo)
            self.show()
            self.raise_()
        else:
            # 解锁：重新创建窗口以移除 WindowTransparentForInput
            # （该标志在 Windows 上无法动态移除，必须重建窗口）
            self.hide()
            self.setWindowFlags(
                Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
                | Qt.WindowType.Tool
            )
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
            self.setMouseTracking(True)
            self.setGeometry(geo)
            self.show()
            self.raise_()
            self.activateWindow()
            self.setFocus()

    @property
    def renderer(self) -> DanmakuRenderer:
        return self._renderer

    def nativeEvent(self, eventType, message):
        """拦截 Windows WM_NCHITTEST，确保分层窗口能正确接收鼠标事件。

        WA_TranslucentBackground 在 Windows 上创建 WS_EX_LAYERED 分层窗口，
        系统可能对透明像素返回 HTTRANSPARENT，导致鼠标事件无法到达 widget。
        这里无条件返回 HTCLIENT，确保整个窗口区域都可交互。
        """
        if sys.platform == "win32" and eventType == b"windows_generic_MSG":
            msg = ctypes.cast(int(message), ctypes.POINTER(_NativeMSG)).contents
            if msg.message == WM_NCHITTEST:
                return True, HTCLIENT
        return super().nativeEvent(eventType, message)

    def paintEvent(self, event: QPaintEvent):
        """绘制弹幕和半透明背景。"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # 绘制半透明背景
        bg_opacity = self._settings.get("bg_opacity", 85) / 100.0
        bg_alpha = int(bg_opacity * 255 * 0.3)
        # 当用户设置 bg_opacity=0 时，使用 alpha=1 而不是 0
        # 原因：Windows 分层窗口中 alpha=0 的像素会被认为是"穿透"的，无法接收鼠标事件
        # alpha=1 视觉上几乎不可见，但能确保窗口空白区域可以接收鼠标事件
        if bg_alpha == 0:
            bg_alpha = 1
        bg_color = QColor(0, 0, 0, bg_alpha)
        painter.fillRect(self.rect(), bg_color)

        # 调整模式下绘制边框提示，并绘制可拖拽区域
        if not self._locked:
            border_color = QColor(255, 255, 255, 80)
            painter.setPen(border_color)
            painter.drawRect(self.rect().adjusted(1, 1, -1, -1))

        # 绘制弹幕
        self._renderer.paint(painter)
        painter.end()


    def mousePressEvent(self, event: QMouseEvent):
        """调整模式下支持拖拽移动和边缘缩放。"""
        print(f"[DEBUG] mousePressEvent: locked={self._locked}, button={event.button()}")
        if self._locked:
            return
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            edge = self._get_resize_edge(pos)

            if edge:
                # 开始缩放
                self._resize_edge = edge
                self._resize_start_pos = event.globalPosition().toPoint()
                self._resize_start_geo = self.geometry()
                print(f"[DEBUG] 缩放开始: edge={edge}")
            else:
                # 开始拖拽移动（使用 geometry 避免 Windows 不可见边框偏移）
                self._drag_pos = event.globalPosition().toPoint() - self.geometry().topLeft()
                print(f"[DEBUG] 拖拽开始: {self._drag_pos}")

            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        """调整模式下拖拽移动窗口或缩放窗口。"""
        if self._locked:
            return

        # 如果正在缩放
        if self._resize_edge and self._resize_start_pos and self._resize_start_geo:
            delta = event.globalPosition().toPoint() - self._resize_start_pos
            geo = self._resize_start_geo
            min_w, min_h = self.minimumWidth(), self.minimumHeight()

            new_geo = geo.adjusted(0, 0, 0, 0)

            # 处理水平方向
            if self._resize_edge & Qt.Edge.LeftEdge:
                new_w = max(min_w, geo.width() - delta.x())
                new_geo.setLeft(geo.right() - new_w)
            elif self._resize_edge & Qt.Edge.RightEdge:
                new_w = max(min_w, geo.width() + delta.x())
                new_geo.setRight(geo.left() + new_w)

            # 处理垂直方向
            if self._resize_edge & Qt.Edge.TopEdge:
                new_h = max(min_h, geo.height() - delta.y())
                new_geo.setTop(geo.bottom() - new_h)
            elif self._resize_edge & Qt.Edge.BottomEdge:
                new_h = max(min_h, geo.height() + delta.y())
                new_geo.setBottom(geo.top() + new_h)

            self.setGeometry(new_geo)
            print(f"[DEBUG] 缩放: {new_geo.width()}x{new_geo.height()}")
            event.accept()
            return

        # 如果正在拖拽移动
        if self._drag_pos is not None:
            new_pos = event.globalPosition().toPoint() - self._drag_pos
            print(f"[DEBUG] mouseMoveEvent: moving to {new_pos}")
            self.move(new_pos)
            event.accept()
            return

        # 如果没有在拖拽或缩放，更新鼠标光标
        pos = event.position().toPoint()
        edge = self._get_resize_edge(pos)
        cursor = self._get_resize_cursor(edge)
        self.setCursor(cursor)

    def mouseReleaseEvent(self, event: QMouseEvent):
        """释放拖拽或缩放，保存位置。"""
        print(f"[DEBUG] mouseReleaseEvent: drag_pos={self._drag_pos}, resize_edge={self._resize_edge}")
        self._drag_pos = None
        self._resize_edge = None
        self._resize_start_pos = None
        self._resize_start_geo = None
        self._save_state()

    def moveEvent(self, event):
        """窗口移动时保存位置。"""
        super().moveEvent(event)
        self._save_state()

    def resizeEvent(self, event):
        """窗口大小改变时保存。"""
        super().resizeEvent(event)
        self._save_state()

    def closeEvent(self, event):
        """关闭前保存状态。"""
        self._save_state()
        super().closeEvent(event)
