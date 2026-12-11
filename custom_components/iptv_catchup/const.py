"""IPTV Catchup 集成常量（纯标准库，便于本地验证）。"""
from __future__ import annotations

DOMAIN = "iptv_catchup"
DEFAULT_NAME = "IPTV Catchup"

PLATFORMS = ["sensor", "binary_sensor", "button"]

# 配置项（与 homeassistant.const 里的 CONF_* 值一致）
CONF_HOST = "host"
CONF_PORT = "port"
CONF_NAME = "name"
CONF_STATUS_URL = "status_url"
CONF_STATUS_INTERVAL = "status_interval"

DEFAULT_HOST = "192.168.2.2"
DEFAULT_PORT = 5142
DEFAULT_STATUS_INTERVAL = 10
MIN_STATUS_INTERVAL = 5

API_STATUS_PATH = "api/status"
API_CTRL_PATH = "api/ctrl"

CTRL_RESTART = "restart"
CTRL_STOP = "stop"

# 实体附加属性
ATTR_VERSION = "版本"
ATTR_STARTED = "启动时间"
ATTR_UPTIME = "运行秒数"
ATTR_PORTAL = "门户地址"
ATTR_PORTAL_UPDATED = "门户更新时间"
ATTR_TOKEN_AGE_H = "凭据年龄(小时)"
ATTR_SERVICES = "服务"
ATTR_ERROR = "错误原因"
ATTR_PID = "进程 PID"
ATTR_THREADS = "线程数"
ATTR_MEMORY_MB = "内存占用(MB)"
ATTR_CPU_S = "CPU 时间(秒)"
ATTR_BYTES = "字节数"
ATTR_RAW_BPS = "字节/秒"
ATTR_PEAK = "近 1 分钟峰值"
ATTR_EPG_AGE_H = "节目单生成时长(小时)"
ATTR_EPG_GZ_KB = "节目单大小(KB)"
ATTR_M3U_KB = "播放列表大小(KB)"
ATTR_M3U8 = "m3u8 请求"
ATTR_TS = "分片请求"
ATTR_PX_ERR = "代理失败"
ATTR_PX_BYTES = "代理字节"
ATTR_SESSIONS = "sessions"
ATTR_CHANNEL = "频道"
ATTR_SPEED = "速度"
ATTR_SENT = "已发送"
ATTR_PATH = "请求"
ATTR_STATE_CODE = "状态码"
ATTR_KIND = "类型"
ATTR_LIVE = "进行中"
ATTR_TS_PORT = "时移端口"


def build_base_url(host: str, port: int | str) -> str:
    """http://<host>:<port>/ —— host 里已带协议时直接用。"""
    h = (host or "").strip().rstrip("/")
    if h.startswith("http://") or h.startswith("https://"):
        return h + "/"
    return f"http://{h}:{port}/"


def build_status_url(host: str, port: int | str) -> str:
    return build_base_url(host, port) + API_STATUS_PATH


def build_ctrl_url(host: str, port: int | str, action: str) -> str:
    return build_base_url(host, port) + API_CTRL_PATH + "?do=" + action
