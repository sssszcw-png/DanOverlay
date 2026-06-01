"""资源路径工具 — 兼容 PyInstaller 打包和源码运行。"""

import sys
from pathlib import Path


def resource_dir() -> Path:
    """返回运行时的资源根目录。

    PyInstaller 打包后，所有 data 文件解压到 sys._MEIPASS；
    源码运行时，资源根目录为本文件所在目录的上一级（项目根）。
    """
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def resource_path(relative: str) -> str:
    """返回资源文件的绝对路径字符串，用于 Qt url() 等场景。"""
    return str(resource_dir() / relative)
