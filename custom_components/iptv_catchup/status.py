"""IPTV Catchup 状态解析（纯标准库，不依赖 Home Assistant）。

数据源：GET http://<host>:<port>/api/status
字段按 luci-app-tvod 1.2.62 实测整理；所有取值都做容错，缺字段不会让实体变 unknown。

带宽口径与状态页保持一致：/api/status 的 bw 是字节/秒，状态页 fmtBps()
把 >= 1048576 显示为 x.xx Mbps，这里沿用同一换算，避免两处数字对不上。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

MIB = 1048576
GIB = 1073741824


def _int(v: Any, d: int = 0) -> int:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return d


def _float(v: Any, d: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


def _str(v: Any, d: str = "") -> str:
    return d if v is None else str(v)


def _dict(v: Any) -> dict:
    return v if isinstance(v, dict) else {}


def _list(v: Any) -> list:
    return v if isinstance(v, list) else []


def fmt_duration(seconds: int | float | None) -> str | None:
    """秒 -> 3天 5小时 / 5小时 / 23分钟；拿不到秒数时返回 None（实体显示「未知」）。

    不输出秒：轮询每秒一次，带秒会让实体状态一直跳；
    超过一天按「天 + 小时」显示，状态每小时才变一次。
    """
    if seconds is None:
        return None
    try:
        s = max(0, int(seconds))
    except (TypeError, ValueError):
        return None
    d, rem = divmod(s, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    if d:
        return f"{d}天 {h}小时"
    if h:
        return f"{h}小时"
    return f"{m}分钟"


def fmt_bytes(n: Any) -> str:
    """字节 -> 4.20 GB / 1.5 MB / 512 B，与状态页显示一致。"""
    try:
        v = float(n or 0)
    except (TypeError, ValueError):
        return "0 B"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if v < 1024 or unit == "TB":
            return f"{v:.1f} {unit}" if unit != "B" else f"{int(v)} B"
        v /= 1024
    return f"{v:.1f} TB"


def fmt_bps(n: Any) -> str:
    """字节/秒 -> x.xx Mbps / x.x Kbps / x bps，与状态页显示一致。"""
    try:
        v = float(n or 0)
    except (TypeError, ValueError):
        return "0 bps"
    if v >= MIB:
        return f"{v / MIB:.2f} Mbps"
    if v >= 1024:
        return f"{v / 1024:.1f} Kbps"
    return f"{int(v)} bps"


def mbps(n: Any) -> float:
    """带宽传感器数值（Mbps，沿用状态页换算口径）。"""
    return round(_float(n) / MIB, 2)


def gb(n: Any) -> float:
    """累计流量传感器数值（GB）。"""
    return round(_float(n) / GIB, 2)


def mib(n: Any) -> float:
    """内存占用（MB）。"""
    return round(_float(n) / 1024, 1)


@dataclass
class Session:
    """一条取流连接（状态页「连接」表里的一行）。"""

    t: str = ""
    ip: str = ""
    chan: str = ""
    kind: str = ""
    code: int = 0
    bps: float = 0.0
    bytes_sent: int = 0
    ms: int = 0
    path: str = ""
    raw: str = ""
    live: bool = True

    def as_dict(self) -> dict:
        return {
            "时间": self.t,
            "频道": self.chan,
            "类型": self.kind,
            "状态": self.code,
            "速度": fmt_bps(self.bps),
            "已发送": fmt_bytes(self.bytes_sent),
            "耗时": f"{self.ms} ms",
            "请求": self.path,
        }


@dataclass
class ClientStatus:
    """按客户端 IP 聚合（与 rtp2httpd 集成一致，不按 IP:端口建实体）。

    回看/HLS 每个分片都是一条连接、端口每次都变；按连接建实体会导致
    实体每十几秒增删一次，所以同一 IP 的多条流合并成一个实体，明细放 sessions。
    """

    ip: str
    sessions: list[Session] = field(default_factory=list)

    @property
    def key(self) -> str:
        return self.ip

    @property
    def live_sessions(self) -> list[Session]:
        return [s for s in self.sessions if s.live]

    def state_for(self, english: bool = False) -> str:
        n = len(self.live_sessions)
        if not n:
            return "Ended" if english else "已结束"
        if n > 1:
            return f"{n} streams" if english else f"{n} 个流"
        return self.live_sessions[0].kind or ("Streaming" if english else "取流中")

    @property
    def state(self) -> str:
        return self.state_for()

    @property
    def channel_list(self) -> list[str]:
        seen: list[str] = []
        for s in self.live_sessions:
            if s.chan and s.chan not in seen:
                seen.append(s.chan)
        return seen

    def channel_for(self, english: bool = False) -> str:
        names = self.channel_list
        if not names:
            return "Unknown" if english else "未知"
        if len(names) == 1:
            return names[0]
        return f"{len(names)} channels" if english else f"{len(names)} 个频道"

    @property
    def channel(self) -> str:
        return self.channel_for()

    @property
    def bps(self) -> float:
        return sum(s.bps for s in self.live_sessions)

    @property
    def bytes_sent(self) -> int:
        return sum(s.bytes_sent for s in self.live_sessions)

    def as_dict(self) -> dict:
        first = self.live_sessions[0] if self.live_sessions else None
        return {
            "客户端": self.ip,
            "状态": self.state,
            "频道": self.channel,
            "速度": fmt_bps(self.bps),
            "已发送": fmt_bytes(self.bytes_sent),
            "流数量": len(self.live_sessions),
            "请求": first.path if first else "",
            "sessions": [s.as_dict() for s in self.live_sessions],
        }


@dataclass
class ServerStatus:
    """一次 /api/status 轮询的完整快照。"""

    online: bool = False
    error: str | None = None
    ok: bool = False
    ver: str = ""
    channels: int = 0                 # 频道表（门户实时频道数）
    portal: str = ""
    portal_ts: int = 0               # 门户/CDN 凭据最近刷新时间
    token_age_h: float = 0.0
    epg_cached: int = 0              # 节目单缓存条目
    epg_n: int = 0                   # 节目单条数
    epg_age_h: float = 0.0
    epg_gz_kb: float = 0.0
    m3u_channels: int = 0            # 播放列表台数
    m3u_catchup: int = 0             # 可回看频道台数
    m3u_kb: float = 0.0
    services: list[dict] = field(default_factory=list)
    uptime_s: int = 0
    started: str = ""
    port: str = ""
    ts_port: str = ""
    proc: dict = field(default_factory=dict)
    req: dict = field(default_factory=dict)
    px: dict = field(default_factory=dict)
    media: int = 0                   # 代理流量累计字节
    bw: float = 0.0                  # 当前带宽（字节/秒）
    bw_hist: list = field(default_factory=list)
    clients: list[ClientStatus] = field(default_factory=list)

    @property
    def client_count(self) -> int:
        return len(self.clients)

    @property
    def peak_bw(self) -> float:
        return max([_float(x) for x in self.bw_hist] + [0.0])


def parse_status(raw: dict) -> ServerStatus:
    """把 /api/status 的 JSON 解析成 ServerStatus。不做网络请求，便于本地实测。"""
    d = _dict(raw)
    epg = _dict(d.get("epgxml"))
    m3u = _dict(d.get("m3u"))
    st = ServerStatus(
        online=True,
        ok=bool(d.get("ok")),
        ver=_str(d.get("ver")),
        channels=_int(d.get("channels")),
        portal=_str(d.get("portal")),
        portal_ts=_int(d.get("portal_ts")),
        token_age_h=_float(d.get("token_age_h")),
        epg_cached=_int(d.get("epg_cached")),
        epg_n=_int(epg.get("n")),
        epg_age_h=_float(epg.get("age_h")),
        epg_gz_kb=_float(epg.get("gz_kb")),
        m3u_channels=_int(m3u.get("channels")),
        m3u_catchup=_int(m3u.get("catchup")),
        m3u_kb=_float(m3u.get("kb")),
        services=[_dict(x) for x in _list(d.get("services"))],
        uptime_s=_int(d.get("uptime_s")),
        started=_str(d.get("started")),
        port=_str(d.get("port")),
        ts_port=_str(d.get("ts_port")),
        proc=_dict(d.get("proc")),
        req=_dict(d.get("req")),
        px=_dict(d.get("px")),
        media=_int(d.get("media")),
        bw=_float(d.get("bw")),
        bw_hist=_list(d.get("bw_hist")),
    )
    # 只保留进行中的连接；已结束的由服务端保留 10 分钟，不该在 HA 里变成僵尸实体
    by_ip: dict[str, ClientStatus] = {}
    for row in _list(d.get("conns")):
        c = _dict(row)
        if not c.get("live"):
            continue
        ip = _str(c.get("ip")) or "未知"
        sess = Session(
            t=_str(c.get("t")),
            ip=ip,
            chan=_str(c.get("chan")),
            kind=_str(c.get("kind")),
            code=_int(c.get("c")),
            bps=_float(c.get("bps")),
            bytes_sent=_int(c.get("bytes")),
            ms=_int(c.get("ms")),
            path=_str(c.get("path")),
            raw=_str(c.get("raw")),
            live=True,
        )
        by_ip.setdefault(ip, ClientStatus(ip=ip)).sessions.append(sess)
    st.clients = list(by_ip.values())
    return st


def offline_status(error: str) -> ServerStatus:
    st = ServerStatus(online=False, error=error)
    return st
