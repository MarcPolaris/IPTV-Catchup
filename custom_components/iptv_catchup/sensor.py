"""传感器平台。

固定传感器：服务状态 / 运行时长 / 活跃连接 / 当前总带宽 / 累计流量 /
累计请求 / 请求错误 / 可回看频道 / 频道表 / 节目单 / 节目单缓存 /
播放列表 / 工作线程数。

动态传感器（随客户端连入、断开自动增删，按 IP 聚合）：
- 客户端 <IP>：连接状态（属性含频道、速度、已发送与该 IP 全部会话明细）
- 客户端 <IP> 频道：正在播放的频道名

两个硬性要求（rtp2httpd 集成踩过的坑）：
1. 实体必须继承 SensorEntity，只继承 CoordinatorEntity 会静默变成「未知」；
2. 轮询失败抛 UpdateFailed 保留上次数据，别静默返回 0 污染历史。
「服务状态」覆写 available，离线时也显示「离线」而不是消失。
"""
from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .i18n import is_zh, pick
from .const import (
    ATTR_BYTES,
    ATTR_CPU_S,
    ATTR_EPG_AGE_H,
    ATTR_EPG_GZ_KB,
    ATTR_ERROR,
    ATTR_M3U_KB,
    ATTR_MEMORY_MB,
    ATTR_PEAK,
    ATTR_PID,
    ATTR_PORTAL,
    ATTR_PORTAL_UPDATED,
    ATTR_PX_BYTES,
    ATTR_RAW_BPS,
    ATTR_SERVICES,
    ATTR_STARTED,
    ATTR_THREADS,
    ATTR_TOKEN_AGE_H,
    ATTR_TS_PORT,
    ATTR_UPTIME,
    ATTR_VERSION,
    CONF_NAME,
    DEFAULT_NAME,
    DOMAIN,
)
from .coordinator import IptvCatchupCoordinator
from .registry_utils import purge_client_entities
from .status import ClientStatus, ServerStatus, fmt_bps, fmt_bytes, fmt_duration, gb, mbps

_LOGGER = logging.getLogger(__name__)
CLIENT_UID_PREFIX = "_cli_"


def _uid(entry_id: str, suffix: str) -> str:
    return f"{entry_id}_sen_{suffix}"


def _client_uid(entry_id: str, ip: str, suffix: str) -> str:
    digest = hashlib.sha1(ip.encode("utf-8")).hexdigest()[:10]
    return f"{entry_id}{CLIENT_UID_PREFIX}{digest}_{suffix}"


def _device_info(entry: ConfigEntry, coord: IptvCatchupCoordinator) -> DeviceInfo:
    """设备页信息。注意：device_registry 没有 picture_url 字段，品牌图走 brand/。"""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.data.get(CONF_NAME) or DEFAULT_NAME,
        manufacturer="IPTV Catchup",
        model=pick(coord.hass, "7 天回看 / 2 小时时移", "7-day catchup / 2-hour timeshift"),
        sw_version=(coord.data.ver if coord.data else None) or None,
        configuration_url=coord.base_url,
    )


def _service_attrs(coord: IptvCatchupCoordinator) -> dict:
    s = coord.data
    updated = "—"
    if s.portal_ts:
        try:
            updated = datetime.fromtimestamp(s.portal_ts).strftime("%Y-%m-%d %H:%M:%S")
        except (ValueError, OSError, OverflowError):
            updated = str(s.portal_ts)
    services = [
        f"{x.get('desc') or x.get('name', '')}（{x.get('port', '')}）："
        + ("运行中" if x.get("running") else "已停止")
        for x in s.services
    ]
    return {
        ATTR_VERSION: s.ver,
        ATTR_STARTED: s.started,
        ATTR_PORTAL: s.portal,
        ATTR_PORTAL_UPDATED: updated,
        ATTR_TOKEN_AGE_H: s.token_age_h,
        ATTR_TS_PORT: s.ts_port,
        ATTR_SERVICES: services,
        ATTR_ERROR: coord.last_error or "",
    }


@dataclass(frozen=True)
class Desc:
    key: str
    name: str
    name_en: str
    unit: str | None
    icon: str
    value: Callable[[ServerStatus], Any]
    numeric: bool = False
    attrs: Callable[[IptvCatchupCoordinator], dict] | None = None


EN_UNITS = {"个": None, "次": None}


DESCS: tuple[Desc, ...] = (
    Desc("service", "服务状态", "Service status", None, "mdi:server",
         lambda s: "运行中" if s.ok else "异常", attrs=_service_attrs),
    Desc("uptime", "运行时长", "Uptime", None, "mdi:clock-outline",
         lambda s: fmt_duration(s.uptime_s),
         attrs=lambda c: {ATTR_UPTIME: c.data.uptime_s, ATTR_STARTED: c.data.started}),
    Desc("clients", "活跃连接", "Active connections", "个", "mdi:account-network",
         lambda s: s.client_count, numeric=True),
    Desc("bandwidth", "当前总带宽", "Total bandwidth", "Mbps", "mdi:speedometer",
         lambda s: mbps(s.bw), numeric=True,
         attrs=lambda c: {ATTR_RAW_BPS: c.data.bw,
                          ATTR_PEAK: fmt_bps(c.data.peak_bw)}),
    Desc("traffic", "累计流量", "Total traffic", "GB", "mdi:chart-areaspline",
         lambda s: gb(s.media), numeric=True,
         attrs=lambda c: {ATTR_BYTES: c.data.media,
                          "易读格式": fmt_bytes(c.data.media)}),
    Desc("requests", "累计请求", "Total requests", "次", "mdi:counter",
         lambda s: s.req.get("total", 0), numeric=True,
         attrs=lambda c: {ATTR_BYTES: c.data.req.get("bytes", 0)}),
    Desc("errors", "请求错误", "Request errors", "次", "mdi:alert-circle-outline",
         lambda s: s.req.get("err", 0), numeric=True,
         attrs=lambda c: {
             "代理失败": c.data.px.get("err", 0),
             "m3u8 请求": c.data.px.get("m3u8", 0),
             "分片请求": c.data.px.get("ts", 0),
             ATTR_PX_BYTES: c.data.px.get("bytes", 0),
         }),
    Desc("catchup", "可回看频道", "Catchup channels", "个", "mdi:rewind",
         lambda s: s.m3u_catchup, numeric=True),
    Desc("channels", "频道表", "Channels", "个", "mdi:format-list-bulleted",
         lambda s: s.channels, numeric=True),
    Desc("epg", "节目单", "EPG entries", "条", "mdi:calendar-text",
         lambda s: s.epg_n, numeric=True,
         attrs=lambda c: {ATTR_EPG_AGE_H: c.data.epg_age_h,
                          ATTR_EPG_GZ_KB: c.data.epg_gz_kb}),
    Desc("epg_cached", "节目单缓存", "EPG cache", "条", "mdi:cached",
         lambda s: s.epg_cached, numeric=True),
    Desc("playlist", "播放列表", "Playlist", "个", "mdi:playlist-play",
         lambda s: s.m3u_channels, numeric=True,
         attrs=lambda c: {ATTR_M3U_KB: c.data.m3u_kb}),
    Desc("workers", "工作线程数", "Worker threads", "个", "mdi:cog-outline",
         lambda s: s.proc.get("threads", 0), numeric=True,
         attrs=lambda c: {ATTR_PID: c.data.proc.get("pid", 0),
                          ATTR_MEMORY_MB: round(c.data.proc.get("mem_kb", 0) / 1024, 1),
                          ATTR_CPU_S: c.data.proc.get("cpu_s", 0),
                          ATTR_THREADS: c.data.proc.get("threads", 0)}),
)


class IptvCatchupSensor(CoordinatorEntity, SensorEntity):
    """固定状态传感器。必须同时继承 SensorEntity，否则 state 恒为 None。"""

    _attr_has_entity_name = False

    def __init__(
        self, coord: IptvCatchupCoordinator, entry: ConfigEntry, desc: Desc
    ) -> None:
        super().__init__(coord)
        self._desc = desc
        self._attr_unique_id = _uid(entry.entry_id, desc.key)
        self._attr_name = pick(coord.hass, desc.name, desc.name_en)
        self._attr_icon = desc.icon
        unit = desc.unit
        if unit and not is_zh(coord.hass):
            # 个/次 这类中文量词在英文界面不显示，避免「5 个」
            unit = EN_UNITS.get(unit)
        self._attr_native_unit_of_measurement = unit
        if desc.numeric:
            self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_device_info = _device_info(entry, coord)
        self._update_from_data()

    def _update_from_data(self) -> None:
        s = self.coordinator.data or ServerStatus()
        self._attr_native_value = self._desc.value(s)
        if self._desc.key == "service":
            if not self.coordinator.last_update_success:
                # 轮询失败时协调器保留的是上次成功快照，这里必须显示「离线」
                self._attr_native_value = pick(self.coordinator.hass, "离线", "Offline")
            elif not is_zh(self.coordinator.hass):
                self._attr_native_value = "Running" if s.ok else "Error"
        if self._desc.attrs:
            self._attr_extra_state_attributes = self._desc.attrs(self.coordinator)
        else:
            self._attr_extra_state_attributes = {}

    @property
    def available(self) -> bool:
        # 「服务状态」永远可见，离线时显示离线，方便做掉线自动化
        if self._desc.key == "service":
            return True
        return super().available

    @callback
    def _handle_coordinator_update(self) -> None:
        self._update_from_data()
        self.async_write_ha_state()


class ClientSensor(CoordinatorEntity, SensorEntity):
    """某个客户端 IP 的连接状态（同一 IP 多条流合并）。"""

    _attr_has_entity_name = False

    def __init__(
        self, coord: IptvCatchupCoordinator, entry: ConfigEntry, ip: str,
        kind: str = "state",
    ) -> None:
        super().__init__(coord)
        self.ip = ip
        self.kind = kind
        self._attr_unique_id = _client_uid(entry.entry_id, ip, kind)
        self._attr_name = pick(
            coord.hass,
            f"客户端 {ip}" + (" 频道" if kind == "channel" else ""),
            f"Client {ip}" + (" channel" if kind == "channel" else ""),
        )
        self._attr_icon = "mdi:television-play" if kind == "channel" else "mdi:lan-connect"
        self._attr_device_info = _device_info(entry, coord)
        self._update_from_data()

    def _client(self) -> ClientStatus | None:
        for c in (self.coordinator.data or ServerStatus()).clients:
            if c.ip == self.ip:
                return c
        return None

    def _update_from_data(self) -> None:
        c = self._client()
        if c is None:
            self._attr_native_value = pick(self.coordinator.hass, "已结束", "Ended")
            self._attr_extra_state_attributes = {}
            return
        if self.kind == "channel":
            self._attr_native_value = c.channel_for(not is_zh(self.coordinator.hass))
            self._attr_extra_state_attributes = {
                "客户端": c.ip,
                "全部频道": c.channel_list,
                "sessions": [s.as_dict() for s in c.live_sessions],
            }
        else:
            self._attr_native_value = c.state_for(not is_zh(self.coordinator.hass))
            self._attr_extra_state_attributes = c.as_dict()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._update_from_data()
        self.async_write_ha_state()


class ClientEntityManager:
    """按 IP 增量创建/删除动态实体，下线时连实体注册表一起清干净。"""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        coord: IptvCatchupCoordinator,
        add: AddEntitiesCallback,
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.coord = coord
        self.add = add
        self._purged_once = False

    @callback
    def sync(self, _=None) -> None:
        if not self.coord.last_update_success:
            # 一次轮询失败不要把在线设备全删掉
            return
        current = {c.ip for c in self.coord.data.clients}
        for ip in current - self.coord.tracked:
            entities = [
                ClientSensor(self.coord, self.entry, ip, "state"),
                ClientSensor(self.coord, self.entry, ip, "channel"),
            ]
            self.add(entities)
            self.coord.entities[ip] = entities
        gone = self.coord.tracked - current
        for ip in gone:
            for ent in self.coord.entities.pop(ip, []):
                self.hass.async_create_task(ent.async_remove())
        self.coord.tracked = current
        keep = {
            _client_uid(self.entry.entry_id, ip, k)
            for ip in current
            for k in ("state", "channel")
        }
        # 启动时清一次（去掉上次留下的「不可用」僵尸实体），此后只在有设备下线时清
        if gone or not self._purged_once:
            purge_client_entities(self.hass, self.entry.entry_id, keep)
            self._purged_once = True


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coord: IptvCatchupCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities([IptvCatchupSensor(coord, entry, d) for d in DESCS])
    manager = ClientEntityManager(hass, entry, coord, async_add_entities)
    manager.sync()
    entry.async_on_unload(coord.async_add_listener(manager.sync))
