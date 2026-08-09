# -*- coding: utf-8 -*-
"""解析器基类与公共数据结构"""

import re
from dataclasses import dataclass, field
from typing import Optional

import requests

from ..logger import get_logger

log = get_logger("parser")


@dataclass
class ParseResult:
    ok: bool = False
    file_name: str = ""
    file_size: str = ""
    direct_url: str = ""
    raw_url: str = ""
    share_url: str = ""
    disk_type: str = ""
    files: list = field(default_factory=list)
    message: str = ""
    extra: dict = field(default_factory=dict)


class BaseParser:
    disk_type: str = ""
    display_name: str = ""
    url_patterns: list[str] = []
    requires_auth: bool = True
    supports_multi_file: bool = False

    def __init__(self, credential: dict | None = None, timeout: int = 30):
        self.credential = credential or {}
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(self.default_headers())

    def default_headers(self) -> dict:
        return {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/126.0.0.0 Safari/537.36"
            ),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }

    def match(self, url: str) -> bool:
        if not url:
            return False
        for pat in self.url_patterns:
            try:
                if re.search(pat, url, re.IGNORECASE):
                    return True
            except re.error:
                continue
        return False

    def resolve(self, share_url: str) -> ParseResult:
        raise NotImplementedError

    def _new_result(self, share_url: str, ok=False) -> ParseResult:
        return ParseResult(
            ok=ok, share_url=share_url, disk_type=self.disk_type
        )

    def _err(self, share_url: str, msg: str) -> ParseResult:
        r = self._new_result(share_url, ok=False)
        r.message = msg
        return r

    def _get(self, url, **kw):
        kw.setdefault("timeout", self.timeout)
        return self.session.get(url, **kw)

    def _post(self, url, **kw):
        kw.setdefault("timeout", self.timeout)
        return self.session.post(url, **kw)

    def _has_credential(self, *keys) -> bool:
        for k in keys:
            if self.credential.get(k):
                return True
        return False
