# -*- coding: utf-8 -*-
"""蓝奏云解析器（无需登录）

实现说明：蓝奏云的解析历史上依赖解析真实 HTML 中的 iframe 'downurl'，
再请求 /ajaxm.php 获取直链。本实现做 HTML 解析 + ajaxm 双重兜底。
"""

import re
import urllib.parse

from .base import BaseParser, ParseResult
from .registry import register_parser
from ..logger import get_logger

log = get_logger("lanzou")

AJAXM_URL = "https://www.lanzou.com/ajaxm.php"


def _extract_id(url: str):
    m = re.search(r"/([a-zA-Z0-9]+)(?:\.html)?(?:\?|$)", url)
    return m.group(1) if m else None


@register_parser
class LanzouParser(BaseParser):
    disk_type = "lanzou"
    display_name = "蓝奏云"
    url_patterns = [
        r"(?<!i)lanzou[a-z]*\.com/",
        r"lanzoui\.com/", r"lanzoux\.com/", r"lanzouy\.com/",
        r"lanzouw\.com/", r"lanzoup\.com/", r"lanzouq\.com/",
    ]
    requires_auth = False

    def default_headers(self):
        h = super().default_headers()
        h.update({
            "Referer": "https://www.lanzou.com/",
        })
        return h

    def resolve(self, share_url: str) -> ParseResult:
        file_id = _extract_id(share_url)
        if not file_id:
            return self._err(share_url, "无法识别蓝奏云分享ID")

        pwd = self._extract_pwd(share_url)
        try:
            page = self._get(share_url, allow_redirects=True)
            html = page.text
        except Exception as e:
            return self._err(share_url, f"请求分享页失败: {e}")

        ajax_data = self._parse_ajax_payload(html)
        if not ajax_data.get("url"):
            iframe = self._parse_iframe(html)
            if iframe:
                ajax_data = {**ajax_data, **iframe}

        if not ajax_data.get("url"):
            return self._err(share_url, "无法从分享页提取下载参数")

        try:
            ajax_data["pwd"] = pwd or ajax_data.get("pwd", "")
            r = self._post(AJAXM_URL, data=ajax_data).json()
        except Exception as e:
            return self._err(share_url, f"ajaxm 请求失败: {e}")

        durl = r.get("dom", "") + r.get("url", "") if r.get("dom") else r.get("url", "")
        if not durl:
            return self._err(share_url, f"ajaxm 未返回直链: {r}")

        res = self._new_result(share_url, ok=True)
        res.file_name = r.get("inf", "") or self._guess_name(durl)
        res.file_size = ""
        res.direct_url = durl
        res.raw_url = durl
        res.message = r.get("inf", "") or "解析成功"
        return res

    def _parse_ajax_payload(self, html):
        data = {"action": "downprocess", "sign": "", "websign": "", "ks": ""}
        m = re.search(r"'action'\s*:\s*'downprocess'", html)
        if not m:
            return data
        sign = re.search(r"'sign'\s*:\s*'([^']+)'", html)
        websign = re.search(r"'websign'\s*:\s*'([^']+)'", html)
        if sign:
            data["sign"] = sign.group(1)
        if websign:
            data["websign"] = websign.group(1)
        return data

    def _parse_iframe(self, html):
        m = re.search(r'<iframe[^>]+src=["\']([^"\']+)["\']', html)
        if not m:
            return {}
        iframe_url = m.group(1)
        if iframe_url.startswith("//"):
            iframe_url = "https:" + iframe_url
        try:
            p = self._get(iframe_url)
            h = p.text
            sign = re.search(r"'sign'\s*:\s*'([^']+)'", h)
            websign = re.search(r"'websign'\s*:\s*'([^']+)'", h)
            out = {}
            if sign:
                out["sign"] = sign.group(1)
            if websign:
                out["websign"] = websign.group(1)
            return out
        except Exception:
            return {}

    def _extract_pwd(self, url):
        m = re.search(r"[?&]password=([^&\s]+)", url, re.IGNORECASE)
        return urllib.parse.unquote(m.group(1)) if m else None

    @staticmethod
    def _guess_name(url):
        m = re.search(r"/([^/]+\.[a-zA-Z0-9]+)", url)
        return m.group(1) if m else ""
