# 弹幕桌面覆盖层 — 设计文档

## 概述

一个桌面工具，在用户观看 B站/斗鱼直播时，将弹幕以滚动文字的形式显示在桌面上。用户无需停留在直播界面即可看到弹幕。

## 技术选型

- **语言：** Python
- **GUI 框架：** PySide6（Qt 官方 Python 绑定，LGPL 许可）
- **弹幕获取：** 直接调用 B站/斗鱼公开 WebSocket API
- **渲染方式：** 单透明窗口 + QPainter 自绘
- **目标平台：** Windows

## 架构

```
┌─────────────┐    ┌──────────────┐    ┌─────────────────┐
│  B站/斗鱼    │───▶│  API 连接层   │───▶│  弹幕队列管理   │
│  WebSocket   │    │  (协议解析)   │    │  (缓冲+分发)    │
└─────────────┘    └──────────────┘    └────────┬────────┘
                                                │
                   ┌──────────────┐    ┌────────▼────────┐
                   │  设置窗口     │───▶│  渲染引擎        │
                   │  (3个Tab)    │    │  (QPainter绘制)  │
                   └──────────────┘    └────────┬────────┘
                                                │
                                        ┌───────▼───────┐
                                        │  弹幕窗口      │
                                        │  (始终置顶)    │
                                        └───────────────┘
```

## 核心组件

### 1. 弹幕窗口（DanmakuWindow）

标准 Windows 窗口，显示滚动弹幕。

**双模式设计：**

| 模式 | 标题栏 | 边框 | 鼠标事件 | 用途 |
|------|--------|------|----------|------|
| 调整模式 | 显示 | 显示 | 正常接收 | 移动、缩放窗口 |
| 锁定模式 | 隐藏 | 隐藏 | 鼠标穿透 | 纯展示，不干扰操作 |

**功能：**
- 可拖拽标题栏移动窗口位置（调整模式）
- 可拖拽四边/四角调整窗口大小（调整模式）
- 锁定模式：隐藏标题栏和边框，开启鼠标穿透（`WA_TransparentForMouseEvents`）
- 通过托盘右键菜单或全局快捷键（默认 `Ctrl+Alt+L`）切换模式
- 始终置顶（可配置）
- 半透明背景（透明度可调）
- 最小化到系统托盘
- 窗口位置和大小自动保存，下次启动恢复

**渲染：**
- 使用 QPainter 在透明 QWidget 上绘制
- 弹幕从右向左滚动
- 每条弹幕独立轨迹，互不重叠
- 支持自定义字体、大小、颜色、透明度

### 2. 设置窗口（SettingsWindow）

分三个 Tab 的配置界面。

#### 连接 Tab
- 平台选择：B站 / 斗鱼（单选按钮）
- 房间号输入：支持直接输入房间号或粘贴直播间 URL
- 连接按钮
- 连接状态指示（绿色=已连接，红色=断开，黄色=连接中）

#### 外观 Tab
- 字体大小：滑块，范围 10px ~ 40px，默认 16px
- 文字透明度：滑块，范围 0% ~ 100%，默认 90%
- 背景透明度：滑块，范围 0% ~ 100%，默认 85%
- 滚动速度：滑块，慢 ~ 快，默认中等
- 文字颜色：预设色板（白/红/黄/绿/蓝/橙/彩虹色）

#### 行为 Tab
- 开机自动启动：开关
- 最小化到托盘：开关，默认开
- 窗口始终置顶：开关，默认开
- 启动时自动连接上次直播间：开关，默认关
- **锁定快捷键：** 可自定义，默认 `Ctrl+Alt+L`，切换调整模式 ↔ 锁定模式

### 3. 系统托盘（SystemTray）

- 托盘图标
- 右键菜单：
  - 显示/隐藏弹幕窗口
  - **锁定/解锁弹幕窗口**（切换调整模式 ↔ 锁定模式）
  - 显示/隐藏设置窗口
  - 断开连接
  - 退出

### 4. API 连接层

#### B站
- 使用 B站直播 WebSocket 协议
- 连接地址：`wss://broadcastlv.chat.bilibili.com/sub`
- 入场消息、弹幕消息解析

#### 斗鱼
- 使用斗鱼直播 WebSocket 协议
- 弹幕消息解析

**统一接口：**
```python
class DanmakuClient:
    def connect(self, platform: str, room_id: str) -> None
    def disconnect(self) -> None
    def on_danmaku(self, callback) -> None  # 注册弹幕回调
```

### 5. 弹幕队列管理

- 接收 API 层推送的弹幕
- 控制弹幕密度，避免瞬间涌入过多弹幕
- 按时间均匀分发给渲染引擎

### 6. 渲染引擎（DanmakuRenderer）

- 在 DanmakuWindow 的 paintEvent 中使用 QPainter 绘制
- 每条弹幕是一个独立的滚动对象，包含：
  - 文字内容
  - Y 坐标（垂直位置）
  - X 坐标（从右向左递减）
  - 字体、大小、颜色、透明度
- 碰撞检测：新弹幕进入时检查 Y 轴是否有重叠，选择空闲轨道
- 弹幕移出屏幕左侧后销毁

## 数据流

```
用户输入房间号
    │
    ▼
API 连接层建立 WebSocket 连接
    │
    ▼
收到弹幕消息 → 解析为 DanmakuItem
    │
    ▼
弹幕队列管理 → 控制分发速率
    │
    ▼
渲染引擎 → 创建滚动对象，分配轨道
    │
    ▼
paintEvent → QPainter 绘制所有活跃弹幕
    │
    ▼
弹幕移出屏幕 → 销毁对象
```

## 配置持久化

- 配置文件：`~/.danmaku-overlay/config.json`（跨平台，使用 `pathlib.Path.home()`）
- 窗口状态：`~/.danmaku-overlay/window_state.json`
- 存储内容：所有外观/行为设置 + 窗口位置/大小 + 上次连接的房间

## 文件结构

```
p4/
├── main.py                    # 程序入口（含高 DPI 支持配置）
├── requirements.txt           # 依赖
├── core/
│   ├── __init__.py
│   ├── danmaku_window.py      # 弹幕窗口
│   ├── settings_window.py     # 设置窗口
│   ├── system_tray.py         # 系统托盘
│   ├── renderer.py            # 渲染引擎
│   └── queue_manager.py       # 弹幕队列
├── api/
│   ├── __init__.py
│   ├── base.py                # 统一接口
│   ├── bilibili.py            # B站 API
│   └── douyu.py               # 斗鱼 API
├── config/
│   ├── __init__.py
│   └── settings.py            # 配置管理
└── assets/
    └── icon.png               # 托盘图标
```

## 依赖

```
PySide6>=6.5.0
websockets>=12.0
keyboard>=0.13.0  # 全局快捷键支持
```

## 高 DPI 支持

在 `main.py` 入口处，必须在创建 `QApplication` 之前设置高 DPI 属性：

```python
import sys
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

# 启用 Qt 高 DPI 缩放（应对 Windows 125%/150% 缩放）
app = QApplication(sys.argv)
app.setStyle("Fusion")  # 避免系统样式在高 DPI 下的兼容问题
```

不开启此配置，弹幕字体在高缩放比例屏幕上会发虚。

## 非功能需求

- **性能：** 同时显示 50+ 条弹幕时保持 60fps 流畅滚动
- **资源占用：** 内存 < 100MB，CPU < 5%（空闲时）
- **稳定性：** WebSocket 断线自动重连
- **响应性：** 设置修改实时生效，无需重启
- **高 DPI：** 正确支持 Windows 125%/150% 缩放，字体清晰不发虚
