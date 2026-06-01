"""主题管理器 - 管理应用主题和样式。"""

import re

from PySide6.QtWidgets import QApplication

from utils.resource import resource_dir, resource_path


class ThemeManager:
    """单例主题管理器。"""

    _instance = None

    @classmethod
    def get_instance(cls):
        """获取 ThemeManager 单例。"""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self._current_theme = None

    def apply_dark_theme(self):
        """应用暗色主题。"""
        qss_path = resource_dir() / "styles" / "dark_theme.qss"
        if qss_path.exists():
            with open(qss_path, "r", encoding="utf-8") as f:
                stylesheet = f.read()
            # 将 QSS 中的 url(相对路径) 替换为绝对路径，确保 PyInstaller 打包后也能找到资源
            stylesheet = self._resolve_qss_urls(stylesheet)
            app = QApplication.instance()
            if app:
                app.setStyleSheet(stylesheet)
            self._current_theme = "dark"

    def _resolve_qss_urls(self, qss: str) -> str:
        """把 QSS 中 url(...) 的相对路径替换为绝对路径。"""
        base = resource_dir() / "styles"

        def _replace(match: re.Match) -> str:
            url = match.group(1)
            # 跳过已经是绝对路径或 data URI 的
            if url.startswith(("http://", "https://", "data:", "/", "qrc:", "\\")):
                return match.group(0)
            abs_path = (base / url).as_posix()
            return f'url("{abs_path}")'

        return re.sub(r'url\(([^)]+)\)', _replace, qss)

    def apply_default_theme(self):
        """恢复 Qt 默认主题。"""
        app = QApplication.instance()
        if app:
            app.setStyleSheet("")
        self._current_theme = None

    def get_current_theme(self):
        """返回当前主题名称。"""
        return self._current_theme
