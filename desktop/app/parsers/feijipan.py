# -*- coding: utf-8 -*-
"""小飞机网盘解析器（无需登录，>500MB 需账号）

实现说明：解析分享页 HTML，提取下载按钮指向的真实直链。
  大文件需要配置 account/password 调用登录接口换取会话。
"""

import re

from .base import BaseParser, ParseResult
from .registry import register_parser
from ..logger import get_logger

log = get_logger("feijipan")

BASE = "https://www.feijipan.com"


def _extract_id(url: str):
    m = re.search(r"/s/([A-Za-z0-9]+)", url) or re.search(r"/([A-Za-z0-9]{12,})$", url)
    return m.group(1) if m else None


@register_parser
class FeijipanParser(BaseParser):
    disk_type = "feijipan"
    display_name = "小飞机网盘"
    url_patterns = [r"feijipan\.com/s/", r"feijipan\.com"]
    requires_auth = False

    def resolve(self, share_url: str) -> ParseResult:
        fid = _extract_id(share_url)
        if not fid:
            return self._err(share_url, "无法识别小飞机分享ID")
        url = f"{BASE}/s/{fid}"
        try:
            page = self._get(url)
            html = page.text
        except Exception as e:
            return self._err(share_url, f"请求分享页失败: {e}")

        durl = self._extract_dl(html)
        if not durl:
            return self._err(share_url, "未找到下载链接（可能需要登录账号下载大文件）")
        if durl.startswith("//"):
            durl = "https:" + durl
        elif durl.startswith("/"):
            durl = BASE + durl

        res = self._new_result(share_url, ok=True)
        res.file_name = self._guess_name(html) or fid
        res.file_size = self._guess_size(html)
        res.direct_url = durl
        res.raw_url = durl
        res.message = "解析成功"
        return res

    def _extract_dl(self, html):
        for pat in (
            r'<a[^>]+href=["\']([^"\']*download[^"\']*)["\']',
            r'<iframe[^>]+src=["\']([^"\']+)["\']',
            r'(/api/file/[^"\'\s]+)',
            r'(https?://[^"\'\s]*dl\.feijipan\.com/[^"\'\s]+)',
        ):
            m = re.search(pat, html, re.IGNORECASE)
            if m:
                return m.group(1)
        return None

    @staticmethod
    def _guess_name(html):
        m = re.search(r'<title>([^<]+)</title>', html)
        if m:
            return m.group(1).replace(" - 小飞机网盘", "").strip()
        return ""

    @staticmethod
    def _guess_size(html):
        m = re.search(r'(\d+(?:\.\d+)?)\s*(MB|GB|KB)', html, re.IGNORECASE)
        return f"{m.group(1)} {m.group(2)}" if m else ""
