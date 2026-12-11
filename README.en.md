<div align="center">

# IPTV Catchup

**IPTV Catchup · Home Assistant integration**<br>
**A Home Assistant integration for IPTV Catchup**

*Status monitoring · service control · per-client streams*

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.1%2B-41BDF5.svg)](https://www.home-assistant.io/)
[![Version](https://img.shields.io/github/v/release/MarcPolaris/IPTV-Catchup)](https://github.com/MarcPolaris/IPTV-Catchup/releases)

[简体中文](README.md) | **English**

</div>

---

Brings IPTV Catchup (the 7-day catchup / 2-hour timeshift frontend running on an
iStoreOS / OpenWrt side router) into Home Assistant: service status, bandwidth,
channel and EPG counts, per-client channel tracking, plus restart / stop buttons.

It talks to the built-in `/api/status` endpoint (default port 5142), reads state and
sends the two control actions — it never changes server configuration.

### Entities

| Type | Entity | Notes |
|---|---|---|
| sensor | `Service status` | Running / Error / Offline (always available) |
| sensor | `Uptime` | `X days Y hours`, exact seconds in attributes |
| sensor | `Active connections` | Current streaming sessions |
| sensor | `Total bandwidth` | Mbps, peak in attributes |
| sensor | `Total traffic` | GB since start, raw bytes in attributes |
| sensor | `Total requests` / `Request errors` | Counters; errors split by proxy / m3u8 / segment |
| sensor | `Catchup channels` / `Channels` | Channel counts |
| sensor | `EPG entries` / `EPG cache` | EPG size, cache age and gzip size in attributes |
| sensor | `Playlist` | m3u channel count, file size in attributes |
| sensor | `Worker threads` | PID, memory and CPU time in attributes |
| sensor | `Client <IP>` (dynamic) | One per streaming device: state (streaming / ended / N streams) |
| sensor | `Client <IP> channel` (dynamic) | Channel(s) that device is watching |
| binary_sensor | `Service online` | Always available, use it for offline automations |
| button | `Restart service` / `Stop service` | The two buttons from the status page |

Client entities are grouped by IP (multiple streams from one device collapse into one
entity) and are removed from the registry when the device stops streaming.

### Installation

**HACS**: HACS → Integrations → ⋮ → Custom repositories → `MarcPolaris/IPTV-Catchup`,
category "Integration" → install, then restart Home Assistant.

**Manual**: copy `custom_components/iptv_catchup` into `config/custom_components/` and restart.

### Configuration

Enter the IPTV Catchup address and port (default 5142) when adding the integration.
Status poll interval and status URL can be changed in the options; saving reloads immediately.

### Notes

- Attribute keys stay in Chinese (existing automations and cards reference them);
  only entity names and states follow the UI language.
- Read-only status plus two control actions — channel zapping belongs to the player.

### License

MIT
