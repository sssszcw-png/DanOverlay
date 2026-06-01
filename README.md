# DanOverlay

直播弹幕桌面覆盖层 — 将 B站/斗鱼直播弹幕实时显示在屏幕任意位置。

## 下载

**[👉 点击下载最新版本](https://github.com/sssszcw-png/DanOverlay/releases/latest)** — 解压即用，无需安装 Python

## 功能特性

- **多平台支持** — B站、斗鱼直播弹幕实时获取
- **透明悬浮窗** — 无边框透明窗口，覆盖在直播画面上
- **自由拖拽** — 鼠标拖动调整位置，支持锁定防止误触
- **自定义样式** — 字体大小、颜色、透明度、滚动速度可调
- **系统托盘** — 最小化到托盘，后台静默运行
- **暗色主题** — 现代感暗色界面

## 安装

### 环境要求

- Python 3.11+

### 安装依赖

```bash
pip install -r requirements.txt
```

## 使用

```bash
python main.py
```

1. 选择平台（B站/斗鱼）
2. 输入房间号或直播间 URL
3. 点击「连接」
4. 弹幕窗口会自动显示，可拖拽到任意位置
5. 点击「锁定弹幕窗口」防止误触移动

## 项目结构

```
├── main.py              # 程序入口
├── api/                 # 直播平台 API
│   ├── base.py          # 抽象基类
│   ├── bilibili.py      # B站 WebSocket 协议
│   └── douyu.py         # 斗鱼 TCP 协议
├── core/                # 核心功能
│   ├── danmaku_window.py # 弹幕悬浮窗
│   ├── renderer.py      # 弹幕渲染器
│   ├── queue_manager.py # 弹幕队列
│   └── settings_window.py # 设置界面
├── config/              # 配置管理
├── styles/              # 主题样式
└── utils/               # 工具函数
```

## 配置

配置文件保存在 `~/.danmaku-overlay/config.json`，支持以下选项：

| 选项 | 说明 | 默认值 |
|------|------|--------|
| `platform` | 直播平台 | `bilibili` |
| `room_id` | 房间号 | - |
| `font_size` | 字体大小 | `16` |
| `text_opacity` | 文字透明度 | `90` |
| `bg_opacity` | 背景透明度 | `85` |
| `scroll_speed` | 滚动速度 | `5` |
| `text_color` | 文字颜色 | `#FFFFFF` |

## 打包

使用 PyInstaller 打包为可执行文件：

```bash
# Windows
pyinstaller danmaku-overlay.spec

# 或使用构建脚本
.\build.ps1
```

## License

MIT
