"""配置管理模块。"""

import json
from pathlib import Path

CONFIG_DIR = Path.home() / ".danmaku-overlay"
CONFIG_FILE = CONFIG_DIR / "config.json"
WINDOW_STATE_FILE = CONFIG_DIR / "window_state.json"

DEFAULTS = {
    "platform": "bilibili",
    "room_id": "",
    "font_size": 16,
    "text_opacity": 90,
    "bg_opacity": 85,
    "scroll_speed": 5,
    "text_color": "#FFFFFF",
    "minimize_to_tray": True,
    "always_on_top": True,
}


class Settings:
    """应用配置管理。"""

    def __init__(self):
        self._data: dict = {}
        self.load()

    def load(self):
        """从文件加载配置，缺失项用默认值填充。"""
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
            except (json.JSONDecodeError, OSError):
                self._data = {}
        # 用默认值补全缺失项
        for key, value in DEFAULTS.items():
            if key not in self._data:
                self._data[key] = value

    def save(self):
        """保存当前配置到文件。"""
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)

    def get(self, key: str, default=None):
        return self._data.get(key, default)

    def set(self, key: str, value):
        self._data[key] = value
        self.save()

    def __getitem__(self, key):
        return self._data[key]

    def __setitem__(self, key, value):
        self._data[key] = value

    # --- 窗口状态 ---

    def load_window_state(self) -> dict:
        if WINDOW_STATE_FILE.exists():
            try:
                with open(WINDOW_STATE_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError):
                pass
        return {"x": 100, "y": 100, "width": 400, "height": 300}

    def save_window_state(self, state: dict):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(WINDOW_STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
