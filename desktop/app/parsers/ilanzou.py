# -*- coding: utf-8 -*-
"""蓝奏云优享版（ilanzou）解析器

实现说明：解析分享页 HTML，提取真实下载直链。
"""

import re

from .base import BaseParser, ParseResult
from .registry import register_parser
from ..logger import get_logger

log = get_logger("ilanzou")

BASE = "https://www.ilanzou.com"


def _extract_id(url: str):
    m = re.search(r"/s/([A-Za-z0-9]+)", url) or \
        re.search(r"/([A-Za-z0-9]{8,})$", url)
    return m.group(1) if m else None


@register_parser
class ILanzouParser(BaseParser):
    disk_type = "ilanzou"
    display_name = "蓝奏云优享版"
    url_patterns = [r"ilanzou\.com/s/", r"ilanzou\.com"]
    requires_auth = False

    def resolve(self, share_url: str) -> ParseResult:
        fid = _extract_id(share_url)
        if not fid:
            return self._err(share_url, "无法识别蓝奏云优享版分享ID")
        url = f"{BASE}/s/{fid}"
        try:
            page = self._get(url)
            html = page.text
        except Exception as e:
            return self._err(share_url, f"请求分享页失败: {e}")

        durl = self._extract_dl(html)
        if not durl:
            return self._err(share_url, "未找到下载链接")
        if durl.startswith("//"):
            durl = "https:" + durl
        elif durl.startswith("/"):
            durl = BASE + durl

        res = self._new_result(share_url, ok=True)
        res.file_name = self._guess_name(html) or fid
        res.direct_url = durl
        res.raw_url = durl
        res.message = "解析成功"
        return res

    def _extract_dl(self, html):
        for pat in (
            r'<a[^>]+href=["\']([^"\']*down[^"\']*)["\']',
            r'<iframe[^>]+src=["\']([^"\']+)["\']',
            r'(https?://[^"\'\s]*\.ilanzou\.com/[^"\'\s]+/[^"\'\s]+)',
        ):
            m = re.search(pat, html, re.IGNORECASE)
            if m:
                return m.group(1)
        return None

    @staticmethod
    def _guess_name(html):
        m = re.search(r'<title>([^<]+)</title>', html)
        if m:
            return m.group(1).replace(" - 蓝奏云优享版", "").strip()
        return ""
