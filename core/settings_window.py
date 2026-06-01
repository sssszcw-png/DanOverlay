"""设置窗口。分三个 Tab 的配置界面。"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from config.settings import Settings


class ConnectionTab(QWidget):
    """连接设置 Tab。"""

    connect_requested = Signal(str, str)  # platform, room_id
    disconnect_requested = Signal()

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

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
        btn_layout = QHBoxLayout()
        self._connect_btn = QPushButton("连接")
        self._connect_btn.clicked.connect(self._on_connect_clicked)
        btn_layout.addWidget(self._connect_btn)

        self._status_label = QLabel("● 未连接")
        self._status_label.setStyleSheet("color: red; font-weight: bold;")
        btn_layout.addWidget(self._status_label)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        layout.addStretch()

    def _on_connect_clicked(self):
        if self._connect_btn.text() == "连接":
            platform = "bilibili" if self._bilibili_radio.isChecked() else "douyu"
            room_id = self._room_input.text().strip()
            if room_id:
                self._settings.set("platform", platform)
                self._settings.set("room_id", room_id)
                self.connect_requested.emit(platform, room_id)
        else:
            self.disconnect_requested.emit()

    def set_status(self, status: str):
        """设置连接状态: 'connected', 'connecting', 'disconnected'"""
        if status == "connected":
            self._status_label.setText("● 已连接")
            self._status_label.setStyleSheet("color: green; font-weight: bold;")
            self._connect_btn.setText("断开")
        elif status == "connecting":
            self._status_label.setText("● 连接中...")
            self._status_label.setStyleSheet("color: orange; font-weight: bold;")
            self._connect_btn.setText("断开")
        else:
            self._status_label.setText("● 未连接")
            self._status_label.setStyleSheet("color: red; font-weight: bold;")
            self._connect_btn.setText("连接")


class AppearanceTab(QWidget):
    """外观设置 Tab。"""

    settings_changed = Signal()

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        # 字体大小
        font_group = QGroupBox("字体大小")
        font_layout = QHBoxLayout()
        self._font_slider = QSlider(Qt.Orientation.Horizontal)
        self._font_slider.setRange(10, 40)
        self._font_slider.setValue(self._settings.get("font_size", 16))
        self._font_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self._font_slider.setTickInterval(5)
        self._font_label = QLabel(f"{self._font_slider.value()}px")
        self._font_slider.valueChanged.connect(
            lambda v: self._font_label.setText(f"{v}px")
        )
        self._font_slider.valueChanged.connect(self._on_settings_changed)
        font_layout.addWidget(self._font_slider)
        font_layout.addWidget(self._font_label)
        font_group.setLayout(font_layout)
        layout.addWidget(font_group)

        # 文字透明度
        text_opacity_group = QGroupBox("文字透明度")
        text_layout = QHBoxLayout()
        self._text_opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self._text_opacity_slider.setRange(0, 100)
        self._text_opacity_slider.setValue(self._settings.get("text_opacity", 90))
        self._text_opacity_label = QLabel(f"{self._text_opacity_slider.value()}%")
        self._text_opacity_slider.valueChanged.connect(
            lambda v: self._text_opacity_label.setText(f"{v}%")
        )
        self._text_opacity_slider.valueChanged.connect(self._on_settings_changed)
        text_layout.addWidget(self._text_opacity_slider)
        text_layout.addWidget(self._text_opacity_label)
        text_opacity_group.setLayout(text_layout)
        layout.addWidget(text_opacity_group)

        # 背景透明度
        bg_opacity_group = QGroupBox("背景透明度")
        bg_layout = QHBoxLayout()
        self._bg_opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self._bg_opacity_slider.setRange(0, 100)
        self._bg_opacity_slider.setValue(self._settings.get("bg_opacity", 85))
        self._bg_opacity_label = QLabel(f"{self._bg_opacity_slider.value()}%")
        self._bg_opacity_slider.valueChanged.connect(
            lambda v: self._bg_opacity_label.setText(f"{v}%")
        )
        self._bg_opacity_slider.valueChanged.connect(self._on_settings_changed)
        bg_layout.addWidget(self._bg_opacity_slider)
        bg_layout.addWidget(self._bg_opacity_label)
        bg_opacity_group.setLayout(bg_layout)
        layout.addWidget(bg_opacity_group)

        # 滚动速度
        speed_group = QGroupBox("滚动速度")
        speed_layout = QHBoxLayout()
        self._speed_slider = QSlider(Qt.Orientation.Horizontal)
        self._speed_slider.setRange(1, 10)
        self._speed_slider.setValue(self._settings.get("scroll_speed", 5))
        self._speed_label = QLabel(self._get_speed_text(self._speed_slider.value()))
        self._speed_slider.valueChanged.connect(
            lambda v: self._speed_label.setText(self._get_speed_text(v))
        )
        self._speed_slider.valueChanged.connect(self._on_settings_changed)
        speed_layout.addWidget(self._speed_slider)
        speed_layout.addWidget(self._speed_label)
        speed_group.setLayout(speed_layout)
        layout.addWidget(speed_group)

        # 文字颜色
        color_group = QGroupBox("文字颜色")
        color_layout = QHBoxLayout()
        color_layout.setSpacing(10)
        self._color_buttons: list[QPushButton] = []
        colors = [
            ("白色", "#FFFFFF"),
            ("红色", "#FF6B6B"),
            ("黄色", "#FFD93D"),
            ("绿色", "#6BCB77"),
            ("蓝色", "#4D96FF"),
            ("橙色", "#FF9A76"),
            ("彩虹", "rainbow"),
        ]
        current_color = self._settings.get("text_color", "#FFFFFF")
        for name, color in colors:
            btn = QPushButton()
            btn.setFixedSize(32, 32)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(name)
            btn.clicked.connect(lambda checked, c=color: self._set_color(c))

            # 圆形样式
            if color == "rainbow":
                btn.setStyleSheet("""
                    QPushButton {
                        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                            stop:0 #FF6B6B, stop:0.25 #FFD93D,
                            stop:0.5 #6BCB77, stop:0.75 #4D96FF);
                        border: 2px solid #555;
                        border-radius: 16px;
                    }
                    QPushButton:hover {
                        border: 2px solid #0096ff;
                    }
                """)
            else:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {color};
                        border: 2px solid #555;
                        border-radius: 16px;
                    }}
                    QPushButton:hover {{
                        border: 2px solid #0096ff;
                    }}
                """)

            if color == current_color:
                btn.setStyleSheet(btn.styleSheet().replace(
                    "border: 2px solid #555", "border: 3px solid #0096ff"
                ))

            self._color_buttons.append(btn)
            color_layout.addWidget(btn)

        self._color_preview = QLabel()
        self._color_preview.setFixedSize(32, 32)
        if current_color == "rainbow":
            self._color_preview.setStyleSheet("""
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #FF6B6B, stop:0.25 #FFD93D,
                    stop:0.5 #6BCB77, stop:0.75 #4D96FF);
                border: 2px solid #555;
                border-radius: 16px;
            """)
        else:
            self._color_preview.setStyleSheet(f"""
                background-color: {current_color};
                border: 2px solid #555;
                border-radius: 16px;
            """)
        color_layout.addWidget(self._color_preview)
        color_layout.addStretch()
        color_group.setLayout(color_layout)
        layout.addWidget(color_group)

        layout.addStretch()

    def _get_speed_text(self, speed: int) -> str:
        if speed <= 3:
            return "慢"
        elif speed <= 7:
            return "中等"
        else:
            return "快"

    def _set_color(self, color: str):
        self._settings.set("text_color", color)

        # 更新预览标签
        if color == "rainbow":
            self._color_preview.setStyleSheet("""
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #FF6B6B, stop:0.25 #FFD93D,
                    stop:0.5 #6BCB77, stop:0.75 #4D96FF);
                border: 2px solid #555;
                border-radius: 16px;
            """)
        else:
            self._color_preview.setStyleSheet(f"""
                background-color: {color};
                border: 2px solid #555;
                border-radius: 16px;
            """)

        # 更新按钮边框
        for btn in self._color_buttons:
            btn_style = btn.styleSheet()
            if "border: 3px solid" in btn_style:
                btn.setStyleSheet(btn_style.replace("border: 3px solid #0096ff", "border: 2px solid #555"))

        # 高亮当前按钮
        for btn in self._color_buttons:
            if btn.toolTip() == self._get_color_name(color):
                btn.setStyleSheet(btn.styleSheet().replace(
                    "border: 2px solid #555", "border: 3px solid #0096ff"
                ))
        self.settings_changed.emit()

    def _get_color_name(self, color: str) -> str:
        color_map = {
            "#FFFFFF": "白色",
            "#FF6B6B": "红色",
            "#FFD93D": "黄色",
            "#6BCB77": "绿色",
            "#4D96FF": "蓝色",
            "#FF9A76": "橙色",
            "rainbow": "彩虹",
        }
        return color_map.get(color, "")

    def _on_settings_changed(self):
        self._settings.set("font_size", self._font_slider.value())
        self._settings.set("text_opacity", self._text_opacity_slider.value())
        self._settings.set("bg_opacity", self._bg_opacity_slider.value())
        self._settings.set("scroll_speed", self._speed_slider.value())
        self.settings_changed.emit()


class BehaviorTab(QWidget):
    """行为设置 Tab。"""

    settings_changed = Signal()

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        # 最小化到托盘
        self._minimize_to_tray_check = QCheckBox("最小化到系统托盘")
        self._minimize_to_tray_check.setChecked(
            self._settings.get("minimize_to_tray", True)
        )
        self._minimize_to_tray_check.stateChanged.connect(self._on_settings_changed)
        layout.addWidget(self._minimize_to_tray_check)

        # 窗口始终置顶
        self._always_on_top_check = QCheckBox("窗口始终置顶")
        self._always_on_top_check.setChecked(
            self._settings.get("always_on_top", True)
        )
        self._always_on_top_check.stateChanged.connect(self._on_settings_changed)
        layout.addWidget(self._always_on_top_check)

        layout.addStretch()

    def _on_settings_changed(self):
        self._settings.set("minimize_to_tray", self._minimize_to_tray_check.isChecked())
        self._settings.set("always_on_top", self._always_on_top_check.isChecked())
        self.settings_changed.emit()


class SettingsWindow(QWidget):
    """设置窗口，包含三个 Tab。"""

    connect_requested = Signal(str, str)
    disconnect_requested = Signal()
    settings_changed = Signal()

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self._settings = settings
        self.setWindowTitle("设置")
        self.setMinimumSize(400, 350)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        # Tab 控件
        self._tabs = QTabWidget()
        layout.addWidget(self._tabs)

        # 连接 Tab
        self._connection_tab = ConnectionTab(self._settings)
        self._connection_tab.connect_requested.connect(self.connect_requested.emit)
        self._connection_tab.disconnect_requested.connect(self.disconnect_requested.emit)
        self._tabs.addTab(self._connection_tab, "连接")

        # 外观 Tab
        self._appearance_tab = AppearanceTab(self._settings)
        self._appearance_tab.settings_changed.connect(self._on_settings_changed)
        self._tabs.addTab(self._appearance_tab, "外观")

        # 行为 Tab
        self._behavior_tab = BehaviorTab(self._settings)
        self._behavior_tab.settings_changed.connect(self._on_settings_changed)
        self._tabs.addTab(self._behavior_tab, "行为")

    def _on_settings_changed(self):
        self.settings_changed.emit()

    def set_connection_status(self, status: str):
        """设置连接状态。"""
        self._connection_tab.set_status(status)

    def get_connection_tab(self) -> ConnectionTab:
        return self._connection_tab
