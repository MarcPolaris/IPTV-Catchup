"""界面语言判断。

实体名与状态值直接在代码里二选一，不走翻译键：
- 实体名保持不变（中文界面下与旧版完全一致，实体 ID 不受影响）
- 老用户不需要重新配置，属性键仍用中文（已有自动化/卡片引用的就是这些键）
"""
from __future__ import annotations


def is_zh(hass) -> bool:
    """界面语言是否中文（zh、zh-Hans、zh-CN 都算）。"""
    lang = getattr(getattr(hass, "config", None), "language", None) or "zh-Hans"
    return str(lang).lower().startswith("zh")


def pick(hass, zh: str, en: str) -> str:
    """按界面语言二选一。"""
    return zh if is_zh(hass) else en
