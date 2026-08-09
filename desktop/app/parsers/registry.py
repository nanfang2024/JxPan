# -*- coding: utf-8 -*-
"""解析器注册表与分发"""

from typing import Optional

from .base import BaseParser, ParseResult
from ..logger import get_logger

log = get_logger("registry")


_REGISTRY: dict[str, type[BaseParser]] = {}


def register_parser(cls: type[BaseParser]) -> type[BaseParser]:
    if not getattr(cls, "disk_type", ""):
        raise ValueError(f"解析器 {cls.__name__} 缺少 disk_type")
    _REGISTRY[cls.disk_type] = cls
    log.debug(f"注册解析器: {cls.disk_type} -> {cls.__name__}")
    return cls


def get_parser(disk_type: str, credential: dict | None = None,
               timeout: int = 30) -> Optional[BaseParser]:
    cls = _REGISTRY.get(disk_type)
    if not cls:
        return None
    return cls(credential=credential, timeout=timeout)


def list_parsers() -> list[tuple[str, str]]:
    """返回 [(disk_type, display_name), ...]"""
    out = []
    for dt, cls in _REGISTRY.items():
        out.append((dt, getattr(cls, "display_name", dt)))
    return out


def auto_detect(share_url: str, credentials: dict | None = None,
                timeout: int = 30) -> ParseResult:
    if not share_url:
        return ParseResult(ok=False, message="分享链接为空")
    url = share_url.strip()
    for disk_type, cls in _REGISTRY.items():
        cred = (credentials or {}).get(disk_type, {}) if credentials else {}
        inst = cls(credential=cred, timeout=timeout)
        if inst.match(url):
            log.info(f"命中解析器: {disk_type}")
            try:
                return inst.resolve(url)
            except Exception as e:
                log.exception(f"解析异常 [{disk_type}]: {e}")
                r = ParseResult(ok=False, share_url=url, disk_type=disk_type)
                r.message = f"解析异常: {e}"
                return r
    return ParseResult(ok=False, share_url=url, message="未匹配到任何网盘解析器")
