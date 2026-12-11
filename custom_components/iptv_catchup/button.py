"""控制按钮：重启服务 / 停止服务。

对应状态页顶栏的两个按钮（GET /api/ctrl?do=restart|stop）。
服务端先回包再动手，停止服务时连接会被掐断，属正常现象。
"""
from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .i18n import is_zh, pick
from .const import (
    API_CTRL_PATH,
    CONF_NAME,
    CTRL_RESTART,
    CTRL_STOP,
    DEFAULT_NAME,
    DOMAIN,
)
from .coordinator import IptvCatchupCoordinator, post_ctrl

_LOGGER = logging.getLogger(__name__)

BUTTONS = (
    (CTRL_RESTART, "重启服务", "Restart service", "mdi:restart"),
    (CTRL_STOP, "停止服务", "Stop service", "mdi:stop"),
)


def _device_info(entry: ConfigEntry, coord: IptvCatchupCoordinator) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.data.get(CONF_NAME) or DEFAULT_NAME,
        manufacturer="IPTV Catchup",
        model=pick(coord.hass, "7 天回看 / 2 小时时移", "7-day catchup / 2-hour timeshift"),
        configuration_url=coord.base_url,
    )


class CtrlButton(ButtonEntity):
    _attr_has_entity_name = False

    def __init__(
        self,
        coord: IptvCatchupCoordinator,
        entry: ConfigEntry,
        action: str,
        name: str,
        name_en: str,
        icon: str,
    ) -> None:
        self.coord = coord
        self.action = action
        self._attr_unique_id = f"{entry.entry_id}_btn_{action}"
        self._attr_name = pick(coord.hass, name, name_en)
        self._attr_icon = icon
        self._attr_device_info = _device_info(entry, coord)

    async def async_press(self) -> None:
        url = self.coord.base_url + API_CTRL_PATH + "?do=" + self.action
        ok, msg = await post_ctrl(self.hass, url)
        if ok:
            _LOGGER.info("IPTV Catchup 控制指令 %s 已发送 %s", self.action, msg)
            # 重启/停止后状态会短暂变化，立刻拉一次
            await self.coord.async_request_refresh()
        else:
            _LOGGER.warning("IPTV Catchup 控制指令 %s 失败: %s", self.action, msg)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coord: IptvCatchupCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities([CtrlButton(coord, entry, *b) for b in BUTTONS])
