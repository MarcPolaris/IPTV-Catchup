"""二进制传感器：服务在线（掉线自动化用）。"""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_NAME, DEFAULT_NAME, DOMAIN
from .i18n import is_zh, pick
from .coordinator import IptvCatchupCoordinator


def _device_info(entry: ConfigEntry, coord: IptvCatchupCoordinator) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.data.get(CONF_NAME) or DEFAULT_NAME,
        manufacturer="IPTV Catchup",
        model=pick(coord.hass, "7 天回看 / 2 小时时移", "7-day catchup / 2-hour timeshift"),
        configuration_url=coord.base_url,
    )


class OnlineBinarySensor(CoordinatorEntity, BinarySensorEntity):
    """一直可用：服务离线时是 off，而不是「不可用」。"""

    _attr_has_entity_name = False
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coord: IptvCatchupCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coord)
        self._attr_unique_id = f"{entry.entry_id}_bin_online"
        self._attr_name = pick(coord.hass, "服务在线", "Service online")
        self._attr_device_info = _device_info(entry, coord)
        self._attr_is_on = bool(coord.last_update_success and coord.data.ok)

    @property
    def available(self) -> bool:
        return True

    @callback
    def _handle_coordinator_update(self) -> None:
        self._attr_is_on = bool(
            self.coordinator.last_update_success and self.coordinator.data.ok
        )
        self.async_write_ha_state()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coord: IptvCatchupCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities([OnlineBinarySensor(coord, entry)])
