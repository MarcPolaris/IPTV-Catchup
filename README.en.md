<div align="center">

# IPTV Catchup

**IPTV Catchup · Home Assistant integration**<br>
**A Home Assistant integration for IPTV Catchup**

*Status monitoring · service control · per-client streams*

[![Home Assistant Marketplace](https://img.shields.io/badge/Home%20Assistant-Marketplace-41BDF5.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=MarcPolaris&repository=IPTV-Catchup&category=integration)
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

**Marketplace (recommended)**

[![Open in Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=MarcPolaris&repository=IPTV-Catchup&category=integration)

Home Assistant 2026.11 replaced HACS with the built-in **Marketplace**. This repository is not in the default catalog, so add it by link:

1. **Settings → Marketplace → Add from link** (top right).
2. Paste `https://github.com/MarcPolaris/IPTV-Catchup`. The content type is detected as **Integration**; pick it manually if the dialog asks.
3. Open the repository and select **Install**.
4. If Home Assistant asks for a restart, restart from the repair, then add the integration under **Settings → Devices & services**.

Already on HACS? Nothing to do - HACS content and custom repositories are migrated automatically when Home Assistant upgrades to 2026.11 or newer.

<details>
<summary>Home Assistant 2026.10 and older (HACS)</summary>

1. HACS → ⋮ → **Custom repositories** → add `https://github.com/MarcPolaris/IPTV-Catchup`, category **Integration**.
2. Search for **IPTV Catchup** and install it.
3. Restart Home Assistant.

</details>

**Manual**

Copy `custom_components/iptv_catchup` into `config/custom_components/` and restart. A manual install gets no update notifications.

#### Updating

The Marketplace creates an update entity for this repository. New versions show up under **Settings → Updates** together with their release notes; after updating an integration, restart Home Assistant to apply it.

#### Removing

Open the repository page in the Marketplace, select the three-dot menu → **Uninstall**. If the integration is still configured, remove its entry under **Settings → Devices & services** first, or use **Delete and uninstall**.

### Configuration

Enter the IPTV Catchup address and port (default 5142) when adding the integration.
Status poll interval and status URL can be changed in the options; saving reloads immediately.

### Notes

- Attribute keys stay in Chinese (existing automations and cards reference them);
  only entity names and states follow the UI language.
- Read-only status plus two control actions — channel zapping belongs to the player.

### License

MIT
