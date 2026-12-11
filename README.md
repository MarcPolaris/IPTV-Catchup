<div align="center">

# IPTV Catchup

**IPTV Catchup · Home Assistant 集成**<br>
**A Home Assistant integration for IPTV Catchup**

*状态监控 · 服务控制 · 按设备看流*

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.1%2B-41BDF5.svg)](https://www.home-assistant.io/)
[![Version](https://img.shields.io/github/v/release/MarcPolaris/IPTV-Catchup)](https://github.com/MarcPolaris/IPTV-Catchup/releases)

**简体中文** | [English](README.en.md)

</div>

---

把 iStoreOS / OpenWrt 旁路由上的 IPTV Catchup（7 天回看 / 2 小时时移前端）
接入 Home Assistant：看服务状态、带宽、频道表与 EPG 缓存，按设备看谁在看哪个台，
并提供重启 / 停止服务按钮。

接口走 IPTV Catchup 自带的 `/api/status`（默认端口 5142），只读状态 + 两个控制动作，不改服务端配置。

### 实体一览

| 类型 | 实体 | 说明 |
|---|---|---|
| sensor | `服务状态` | 运行中 / 异常 / 离线（永远可用，适合做掉线提醒） |
| sensor | `运行时长` | 显示 `X天 X小时`，属性含精确秒数与启动时间 |
| sensor | `活跃连接` | 当前取流连接数 |
| sensor | `当前总带宽` | 合计带宽（Mbps），属性含峰值 |
| sensor | `累计流量` | 启动以来发送总量（GB），属性含原始字节 |
| sensor | `累计请求` / `请求错误` | 请求计数，错误属性含代理失败 / m3u8 / 分片 |
| sensor | `可回看频道` / `频道表` | 频道数量 |
| sensor | `节目单` / `节目单缓存` | EPG 条数，属性含缓存时间与压缩后大小 |
| sensor | `播放列表` | m3u 频道数，属性含文件大小 |
| sensor | `工作线程数` | 属性含 PID、内存、CPU 时间 |
| sensor | `客户端 <IP>`（动态） | 每个取流设备一个：状态（取流中 / 已结束 / N 个流） |
| sensor | `客户端 <IP> 频道`（动态） | 该设备正在看的频道；多个频道显示「N 个频道」 |
| binary_sensor | `服务在线` | 一直可用，做掉线自动化用 |
| button | `重启服务` / `停止服务` | 对应状态页顶栏两个按钮 |

客户端实体按 IP 聚合（同一设备多路流合并成一个），设备下线后实体自动从注册表清理，不会留下僵尸实体。

### 安装

**HACS**：HACS → 集成 → 右上角 ⋮ → 自定义存储库 → 填 `MarcPolaris/IPTV-Catchup` → 类型选「集成」→ 安装后重启 HA。

**手动**：把 `custom_components/iptv_catchup` 整个目录拷到 HA 的 `config/custom_components/`，重启 HA。

### 配置

添加集成时填 IPTV Catchup 的地址与端口（默认 5142）。选项里可改状态轮询间隔和状态地址，
保存后立即重载生效。

### 已知边界

- 属性键（`客户端`、`全部频道`、`sessions` 等）保持中文，已有自动化与卡片引用这些键，不随界面语言变化。
- 只读 `/api/status` 加两个控制动作，不做频道切换（那属于播放器/前端的事）。

### 许可

MIT
