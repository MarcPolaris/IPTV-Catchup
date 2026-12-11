"""IPTV Catchup 集成入口。

把 iStoreOS/OpenWrt 旁路由上的 IPTV Catchup（7 天回看 / 2 小时时移，
默认端口 5142）接入 Home Assistant：状态监控、服务在线、重启/停止，
以及按客户端 IP 聚合的接入设备实体。

数据全部来自 GET /api/status；控制走 GET /api/ctrl?do=restart|stop。
"""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    CONF_HOST,
    CONF_PORT,
    CONF_STATUS_INTERVAL,
    CONF_STATUS_URL,
    DEFAULT_PORT,
    DEFAULT_STATUS_INTERVAL,
    DOMAIN,
    PLATFORMS,
    build_base_url,
    build_status_url,
)
from .coordinator import IptvCatchupCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """装载集成。首轮状态拉取失败也继续装载，后台按周期自动重试。"""
    host = entry.data[CONF_HOST]
    port = entry.data.get(CONF_PORT, DEFAULT_PORT)
    base_url = build_base_url(host, port)
    status_url = entry.options.get(CONF_STATUS_URL) or build_status_url(host, port)
    interval = entry.options.get(CONF_STATUS_INTERVAL, DEFAULT_STATUS_INTERVAL)

    coord = IptvCatchupCoordinator(hass, status_url, interval, base_url)
    try:
        await coord.async_config_entry_first_refresh()
    except Exception as err:  # noqa: BLE001 - 服务临时离线不阻塞装载
        _LOGGER.warning("IPTV Catchup 首轮状态刷新失败（后台继续重试）: %s", err)

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {"coordinator": coord}
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _LOGGER.info(
        "IPTV Catchup 集成装载完成（%s，状态每 %ss 轮询）", status_url, interval
    )
    return True


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """选项保存后立即重载，不等重启。"""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return ok
