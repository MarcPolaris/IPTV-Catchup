"""数据协调器：轮询 IPTV Catchup 的 /api/status。

失败语义（HA 标准做法）：拉取失败抛 UpdateFailed，DataUpdateCoordinator 保留
上一次成功的数据（self.data 不变、last_update_success=False），实体进入「不可用」
而不是「未知」；恢复后自动回到最新值。「服务状态」传感器覆写 available，
离线时显示「离线」，方便做掉线自动化。
"""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers import aiohttp_client
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN
from .status import ServerStatus, offline_status, parse_status

_LOGGER = logging.getLogger(__name__)
_TIMEOUT = aiohttp.ClientTimeout(total=10)


async def fetch_status(hass: HomeAssistant, url: str) -> ServerStatus:
    """拉取状态；任何网络/解析异常都返回 offline_status，不抛给调用方。"""
    session = aiohttp_client.async_get_clientsession(hass)
    try:
        async with session.get(url, timeout=_TIMEOUT) as resp:
            if resp.status != 200:
                return offline_status(f"HTTP {resp.status}")
            data = await resp.json(content_type=None)
    except asyncio.TimeoutError:
        return offline_status("请求超时")
    except aiohttp.ClientError as err:
        return offline_status(f"连接失败: {err}")
    except Exception as err:  # noqa: BLE001 - 解析异常也要变成「离线」而不是崩溃
        return offline_status(f"解析失败: {err}")
    if not isinstance(data, dict) or "ver" not in data:
        return offline_status("响应不是 IPTV Catchup 状态 JSON")
    return parse_status(data)


async def post_ctrl(hass: HomeAssistant, url: str) -> tuple[bool, str]:
    """调用 /api/ctrl?do=restart|stop。服务端先回包再动手，连接被掐断是正常的。"""
    session = aiohttp_client.async_get_clientsession(hass)
    try:
        async with session.get(url, timeout=_TIMEOUT) as resp:
            ok = resp.status < 400
            return ok, "" if ok else f"HTTP {resp.status}"
    except asyncio.TimeoutError:
        # 停止服务时页面会随服务一起断开，超时通常仍代表指令已送达
        return True, "服务端断开连接（指令通常已送达）"
    except aiohttp.ClientError as err:
        return True, f"服务端断开连接（{err}）"
    except Exception as err:  # noqa: BLE001
        return False, str(err)


class IptvCatchupCoordinator(DataUpdateCoordinator[ServerStatus]):
    """状态协调器：驱动所有传感器与动态客户端实体。"""

    def __init__(
        self, hass: HomeAssistant, url: str, interval: int, base_url: str
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_status",
            update_interval=timedelta(seconds=interval),
        )
        self.url = url
        self.base_url = base_url
        self.data: ServerStatus = ServerStatus()
        self.last_error: str | None = None
        # 已跟踪的客户端 IP / 已创建的动态实体，供刷新时增量增删
        self.tracked: set[str] = set()
        self.entities: dict[str, list] = {}

    async def _async_update_data(self) -> ServerStatus:
        status = await fetch_status(self.hass, self.url)
        if not status.online:
            self.last_error = status.error or "未知错误"
            _LOGGER.warning(
                "IPTV Catchup 状态轮询失败: %s（保留最后已知数据）", self.last_error
            )
            raise UpdateFailed(f"IPTV Catchup 状态轮询失败: {self.last_error}")
        self.last_error = None
        _LOGGER.debug(
            "状态轮询成功: ver=%s clients=%s bw=%s",
            status.ver,
            len(status.clients),
            status.bw,
        )
        return status

    def get_client(self, ip: str) -> object | None:
        for cli in self.data.clients:
            if cli.ip == ip:
                return cli
        return None
