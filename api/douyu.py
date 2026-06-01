"""斗鱼直播 TCP 弹幕协议实现。"""

import asyncio
import re
import struct
import time
from typing import Optional

from api.base import DanmakuClient, DanmakuItem

# 斗鱼弹幕服务器（按优先级排列）
DOUYU_SERVERS = [
    ("danmuproxy.douyu.com", 8601),
    ("danmu.douyu.com", 8601),
]

# 协议常量
STT_MAGIC = 689  # 0x2B1


def _encode_stt(msg: str) -> bytes:
    """编码为斗鱼 STT 协议数据。"""
    return msg.encode("ascii", errors="ignore")


def _make_packet(msg: str) -> bytes:
    """构建斗鱼协议包。长度 = 9 + payload。"""
    payload = _encode_stt(msg)
    header = struct.pack("ii", 9 + len(payload), 9 + len(payload))
    magic = struct.pack("i", STT_MAGIC)
    return header + magic + payload + b"\x00"


def _parse_stt(raw: bytes) -> dict:
    """将斗鱼 STT 格式解码为字典。"""
    text = raw.decode("utf-8", errors="ignore")
    result = {}
    for match in re.finditer(r"(\w+)@=(.*?)/", text):
        result[match.group(1)] = match.group(2)
    return result


def _extract_messages(data: bytes) -> list[dict]:
    """从原始字节中提取所有消息。"""
    messages = []
    for match in re.finditer(b"(type@=.*?)\\x00", data):
        try:
            msg = _parse_stt(match.group(1))
            if msg:
                messages.append(msg)
        except Exception:
            pass
    return messages


class DouyuDanmakuClient(DanmakuClient):
    """斗鱼直播弹幕客户端。"""

    def __init__(self):
        super().__init__()
        self._reader: Optional[asyncio.StreamReader] = None
        self._writer: Optional[asyncio.StreamWriter] = None
        self._room_id: str = ""

    async def connect(self, platform: str, room_id: str):
        self._room_id = room_id
        self._running = True
        self._task = asyncio.create_task(self._run())
        await self._task

    async def _run(self):
        while self._running:
            try:
                # 尝试连接多个服务器
                connected = False
                for host, port in DOUYU_SERVERS:
                    if not self._running:
                        break
                    try:
                        print(f"[斗鱼] 正在连接 {host}:{port}，房间 {self._room_id}")
                        self._reader, self._writer = await asyncio.open_connection(host, port)
                        print(f"[斗鱼] TCP 已连接 {host}:{port}")
                        connected = True
                        break
                    except (OSError, asyncio.TimeoutError) as e:
                        print(f"[斗鱼] 连接 {host} 失败: {e}")
                        continue

                if not connected:
                    if self._running:
                        print("[斗鱼] 所有服务器均不可达，5 秒后重试")
                        await asyncio.sleep(5)
                    continue

                # 1. 登录
                login_pkt = _make_packet(f"type@=loginreq/roomid@={self._room_id}/")
                self._writer.write(login_pkt)
                await self._writer.drain()
                print("[斗鱼] 登录包已发送")

                # 等待登录响应
                resp = await asyncio.wait_for(self._reader.read(4096), timeout=5)
                if resp:
                    msgs = _extract_messages(resp)
                    for m in msgs:
                        print(f"[斗鱼] 登录响应: {m}")

                # 2. 加入弹幕组
                join_pkt = _make_packet(
                    f"type@=joingroup/rid@={self._room_id}/gid@=-9999/"
                )
                self._writer.write(join_pkt)
                await self._writer.drain()
                print("[斗鱼] 加组包已发送")

                # 3. 启动心跳
                heartbeat_task = asyncio.create_task(self._heartbeat())

                # 4. 接收弹幕
                try:
                    while self._running:
                        data = await self._reader.read(4096)
                        if not data:
                            print("[斗鱼] 连接关闭")
                            break
                        messages = _extract_messages(data)
                        for msg in messages:
                            self._handle_message(msg)
                finally:
                    heartbeat_task.cancel()
                    try:
                        await heartbeat_task
                    except asyncio.CancelledError:
                        pass

            except (ConnectionError, OSError) as e:
                print(f"[斗鱼] 连接错误: {e}")
                if self._running:
                    await asyncio.sleep(3)
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"[斗鱼] 未知错误: {e}")
                if self._running:
                    await asyncio.sleep(3)
            finally:
                if self._writer:
                    try:
                        self._writer.close()
                        await self._writer.wait_closed()
                    except Exception:
                        pass
                    self._writer = None
                    self._reader = None

    async def _heartbeat(self):
        while self._running:
            try:
                pkt = _make_packet(f"type@=keeplive/tick@={int(time.time())}/")
                if self._writer:
                    self._writer.write(pkt)
                    await self._writer.drain()
                await asyncio.sleep(15)
            except (ConnectionError, OSError, asyncio.CancelledError):
                break
            except Exception:
                break

    def _handle_message(self, msg: dict):
        msg_type = msg.get("type", "")

        if msg_type == "chatmsg":
            username = msg.get("nn", "")
            content = msg.get("txt", "")
            if content:
                self._emit(DanmakuItem(
                    content=content,
                    username=username,
                    color="#FFFFFF",
                    platform="douyu",
                ))

        elif msg_type == "uenter":
            # 忽略欢迎弹幕
            pass

    async def disconnect(self):
        self._running = False
        if self._writer:
            try:
                self._writer.close()
                await self._writer.wait_closed()
            except Exception:
                pass
            self._writer = None
            self._reader = None
        await super().disconnect()
