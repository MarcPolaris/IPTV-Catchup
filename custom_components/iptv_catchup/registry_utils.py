"""动态实体注册表清理。

只删本集成自己创建的动态客户端实体（unique_id 前缀 <entry_id>_cli_），
绝不碰其它集成或固定传感器。删除实体时若不连注册表一起清，重启后
会残留一堆「不可用」的僵尸实体（rtp2httpd 集成踩过这个坑）。
"""
from __future__ import annotations

import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

_LOGGER = logging.getLogger(__name__)


def purge_client_entities(
    hass: HomeAssistant, entry_id: str, keep_uids: set[str]
) -> int:
    """清掉不在 keep_uids 里的客户端实体，返回清理条数。"""
    registry = er.async_get(hass)
    prefix = f"{entry_id}_cli_"
    removed = 0
    for ent in list(registry.entities.values()):
        uid = ent.unique_id or ""
        if ent.config_entry_id != entry_id or not uid.startswith(prefix):
            continue
        if uid in keep_uids:
            continue
        registry.async_remove(ent.entity_id)
        removed += 1
    if removed:
        _LOGGER.info("IPTV Catchup：清理 %d 个已下线客户端实体", removed)
    return removed
