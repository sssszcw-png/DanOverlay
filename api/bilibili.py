"""B站直播 WebSocket 弹幕协议实现。"""

import asyncio
import hashlib
import json
import struct
import time
import urllib.parse
from functools import reduce
from typing import Optional

import httpx
import websockets

from api.base import DanmakuClient, DanmakuItem

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0",
    "Referer": "https://www.bilibili.com",
    "Accept-Encoding": "gzip, deflate",
}

# 操作码
OP_HEARTBEAT = 2
OP_HEARTBEAT_REPLY = 3
OP_MESSAGE = 5
OP_AUTH = 7
OP_AUTH_REPLY = 8

# 协议版本
PROTO_RAW_JSON = 0
PROTO_HEARTBEAT = 1
PROTO_BROTLI = 3

# WBI 排序表
OE = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35,
    27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13,
    37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4,
    22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36, 20, 34, 44, 52,
]

# 缓存
_buvid3 = ""
_mixin_key = ""


def _encode_packet(op: int, proto: int, data: bytes) -> bytes:
    """编码 B站 WebSocket 协议包。"""
    header = struct.pack(">IHHII", 16 + len(data), 16, proto, op, 1)
    return header + data


def _decode_packet(raw: bytes) -> list[dict]:
    """解码 B站 WebSocket 协议包。"""
    packets = []
    offset = 0
    while offset + 16 <= len(raw):
        total_len, header_len, proto_ver, op, seq = struct.unpack(">IHHII", raw[offset:offset + 16])
        if total_len < 16 or offset + total_len > len(raw):
            break
        body = raw[offset + header_len:offset + total_len]

        if proto_ver == PROTO_BROTLI:
            try:
                import brotli
                body = brotli.decompress(body)
                packets.extend(_decode_packet(body))
            except Exception:
                pass
            offset += total_len
            continue

        if op == OP_HEARTBEAT_REPLY:
            if len(body) >= 16:
                body = body[16:]
            try:
                data = {"view": struct.unpack(">I", body[:4])[0]} if len(body) >= 4 else {}
            except struct.error:
                data = {}
            packets.append({"op": op, "data": data})
        elif op == OP_MESSAGE:
            try:
                msg = json.loads(body.decode("utf-8"))
                packets.append({"op": op, "data": msg})
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass
        elif op == OP_AUTH_REPLY:
            try:
                msg = json.loads(body.decode("utf-8"))
                packets.append({"op": op, "data": msg})
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass

        offset += total_len
    return packets


async def _ensure_buvid():
    """确保 buvid3 已获取。"""
    global _buvid3
    if _buvid3:
        return _buvid3
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                "https://api.bilibili.com/x/frontend/finger/spi",
                headers=HEADERS,
            )
            data = resp.json()
            if data.get("code") == 0:
                _buvid3 = data["data"].get("b_3", "")
                return _buvid3
    except Exception:
        pass
    return ""


async def _ensure_mixin_key():
    """确保 WBI mixin_key 已计算。"""
    global _mixin_key
    if _mixin_key:
        return _mixin_key
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                "https://api.bilibili.com/x/web-interface/nav",
                headers=HEADERS,
            )
            data = resp.json()
            wbi_img = data.get("data", {}).get("wbi_img", {})
            img_url = wbi_img.get("img_url", "")
            sub_url = wbi_img.get("sub_url", "")
            if img_url and sub_url:
                ae = img_url.split("/")[-1].split(".")[0] + sub_url.split("/")[-1].split(".")[0]
                _mixin_key = reduce(lambda s, i: s + (ae[i] if i < len(ae) else ""), OE, "")[:32]
                return _mixin_key
    except Exception:
        pass
    return ""


async def _get_danmu_info(room_id: str) -> dict:
    """获取弹幕服务器配置（带 WBI 签名）。"""
    buvid3 = await _ensure_buvid()
    mixin_key = await _ensure_mixin_key()

    params = {
        "id": room_id,
        "wts": int(time.time()),
    }
    if mixin_key:
        sorted_params = sorted(params.items())
        Ae = urllib.parse.urlencode(sorted_params)
        params["w_rid"] = hashlib.md5((Ae + mixin_key).encode()).hexdigest()

    cookies = {"buvid3": buvid3} if buvid3 else {}
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                "https://api.live.bilibili.com/xlive/web-room/v1/index/getDanmuInfo",
                headers=HEADERS,
                params=params,
                cookies=cookies,
            )
            data = resp.json()
            if data.get("code") == 0:
                return data["data"]
    except Exception:
        pass
    return {}


async def _get_real_room_id(room_id: str) -> Optional[str]:
    """获取真实房间 ID。"""
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"https://api.live.bilibili.com/room/v1/Room/get_info?room_id={room_id}",
                headers=HEADERS,
            )
            data = resp.json()
            if data.get("code") == 0:
                return str(data["data"]["room_id"])
    except Exception:
        pass
    return room_id


class BilibiliDanmakuClient(DanmakuClient):
    """B站直播弹幕客户端。"""

    def __init__(self):
        super().__init__()
        self._ws: Optional[websockets.WebSocketClientProtocol] = None
        self._room_id: str = ""

    async def connect(self, platform: str, room_id: str):
        self._room_id = room_id
        self._running = True

        real_room_id = await _get_real_room_id(room_id)
        if real_room_id:
            self._room_id = real_room_id

        self._task = asyncio.create_task(self._run())
        await self._task  # ← 等待任务完成，否则事件循环关闭时任务会被取消

    async def _run(self):
        while self._running:
            try:
                buvid = await _ensure_buvid()
                print(f"[B站] buvid: {buvid[:16]}..." if buvid else "[B站] buvid: 获取失败")

                danmu_info = await _get_danmu_info(self._room_id)
                token = danmu_info.get("token", "")
                host_list = danmu_info.get("host_list", [])
                print(f"[B站] token: {token[:20]}..." if token else "[B站] token: 无")
                print(f"[B站] 可用服务器: {len(host_list)} 个")

                if not host_list:
                    print("[B站] 无可用服务器，5 秒后重试")
                    await asyncio.sleep(5)
                    continue

                host = host_list[0]
                ws_url = f"wss://{host['host']}:{host['wss_port']}/sub"
                print(f"[B站] 连接: {ws_url}")

                async with websockets.connect(ws_url, additional_headers=HEADERS) as ws:
                    self._ws = ws
                    print("[B站] WebSocket 已连接")

                    auth_data = {
                        "uid": 0,
                        "roomid": int(self._room_id),
                        "protover": 3,
                        "platform": "web",
                        "type": 2,
                        "buvid": buvid,
                        "key": token,
                    }
                    auth_bytes = json.dumps(auth_data, separators=(",", ":")).encode()
                    await ws.send(_encode_packet(OP_AUTH, PROTO_HEARTBEAT, auth_bytes))
                    print("[B站] 认证包已发送")

                    heartbeat_task = asyncio.create_task(self._heartbeat())

                    try:
                        async for message in ws:
                            if not self._running:
                                break
                            packets = _decode_packet(message)
                            for pkt in packets:
                                self._handle_packet(pkt)
                    finally:
                        heartbeat_task.cancel()
                        try:
                            await heartbeat_task
                        except asyncio.CancelledError:
                            pass

            except (websockets.ConnectionClosed, ConnectionError, OSError) as e:
                print(f"[B站] 连接错误: {e}")
                if self._running:
                    await asyncio.sleep(3)
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"[B站] 未知错误: {e}")
                if self._running:
                    await asyncio.sleep(3)

    async def _heartbeat(self):
        while self._running and self._ws:
            try:
                await self._ws.send(_encode_packet(OP_HEARTBEAT, PROTO_HEARTBEAT, b"[object Object]"))
                await asyncio.sleep(30)
            except (websockets.ConnectionClosed, ConnectionError, OSError):
                break
            except asyncio.CancelledError:
                break

    def _handle_packet(self, pkt: dict):
        op = pkt.get("op")

        if op == OP_AUTH_REPLY:
            data = pkt.get("data", {})
            code = data.get("code", -1)
            if code == 0:
                print("[B站] 认证成功！")
            else:
                print(f"[B站] 认证失败: code={code} msg={data.get('message', '')}")

        elif op == OP_HEARTBEAT_REPLY:
            pass  # 人气值

        elif op == OP_MESSAGE:
            data = pkt.get("data", {})
            cmd = data.get("cmd", "")

            if cmd == "DANMU_MSG":
                info = data.get("info", [])
                if len(info) > 1:
                    content = info[1] if isinstance(info[1], str) else ""
                    username = ""
                    if len(info) > 2 and isinstance(info[2], list) and len(info[2]) > 1:
                        username = info[2][1]
                    color = "#FFFFFF"
                    if len(info) > 0 and isinstance(info[0], list):
                        for item in info[0]:
                            if isinstance(item, dict) and item.get("name") == "color":
                                color = item.get("value", "#FFFFFF")

                    self._emit(DanmakuItem(
                        content=content,
                        username=username,
                        color=color,
                        platform="bilibili",
                    ))

            elif cmd == "INTERACT_WORD":
                data_inner = data.get("data", {})
                username = data_inner.get("uname", "")
                if username:
                    self._emit(DanmakuItem(
                        content=f"欢迎 {username} 进入直播间",
                        username="",
                        color="#FFD700",
                        platform="bilibili",
                    ))

    async def disconnect(self):
        self._running = False
        if self._ws:
            try:
                await self._ws.close()
            except Exception:
                pass
            self._ws = None
        await super().disconnect()
