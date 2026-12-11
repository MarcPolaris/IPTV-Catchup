"""配置流：填地址 → 实测 /api/status → 建条目；选项里可改轮询间隔与状态地址。"""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import callback

from .const import (
    CONF_HOST,
    CONF_NAME,
    CONF_PORT,
    CONF_STATUS_INTERVAL,
    CONF_STATUS_URL,
    DEFAULT_HOST,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_STATUS_INTERVAL,
    DOMAIN,
    MIN_STATUS_INTERVAL,
    build_status_url,
)
from .coordinator import fetch_status

_LOGGER = logging.getLogger(__name__)


class IptvCatchupConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            host = str(user_input[CONF_HOST]).strip()
            port = int(user_input[CONF_PORT])
            status = await fetch_status(self.hass, build_status_url(host, port))
            if status.online:
                await self.async_set_unique_id(f"{host}:{port}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=str(user_input.get(CONF_NAME) or DEFAULT_NAME),
                    data=user_input,
                )
            _LOGGER.warning("IPTV Catchup 连接失败: %s", status.error)
            errors["base"] = "cannot_connect"
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=DEFAULT_NAME): str,
                vol.Required(CONF_HOST, default=DEFAULT_HOST): str,
                vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.Coerce(int),
            }
        )
        return self.async_show_form(
            step_id="user", data_schema=schema, errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> config_entries.OptionsFlow:
        return IptvCatchupOptionsFlow()


class IptvCatchupOptionsFlow(config_entries.OptionsFlow):
    """选项流。新旧 HA 都兼容：新版框架注入 config_entry，旧版用 handler 反查。"""

    def _entry(self) -> ConfigEntry | None:
        entry = getattr(self, "config_entry", None)
        if entry is not None:
            return entry
        return self.hass.config_entries.async_get_entry(self.handler)

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        entry = self._entry()
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        cur_interval = (entry.options or {}).get(
            CONF_STATUS_INTERVAL, DEFAULT_STATUS_INTERVAL
        )
        cur_url = (entry.options or {}).get(CONF_STATUS_URL, "")
        if not cur_url and entry is not None:
            cur_url = build_status_url(
                entry.data[CONF_HOST], entry.data.get(CONF_PORT, DEFAULT_PORT)
            )
        schema = vol.Schema(
            {
                vol.Required(CONF_STATUS_INTERVAL, default=cur_interval): vol.All(
                    vol.Coerce(int), vol.Range(min=MIN_STATUS_INTERVAL)
                ),
                vol.Required(CONF_STATUS_URL, default=cur_url): str,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
