# -*- coding: utf-8 -*-
"""移动云盘解析器

实现说明：移动云盘（139 云）API 鉴权为 Authorization + Cookie 双重，
  分享模式请求 caiyun.139.com / openapi。本实现以公开 share 接口为蓝本。
"""

import re

from .base import BaseParser, ParseResult
from .registry import register_parser
from ..logger import get_logger

log = get_logger("yun139")

API = "https://caiyun.139.com"


def _extract_share(url: str):
    m = re.search(r"/web/share\?id=([A-Za-z0-9]+)", url) or \
        re.search(r"/([A-Za-z0-9]{20,})", url)
    if not m:
        return None
    return m.group(1)


@register_parser
class Yun139Parser(BaseParser):
    disk_type = "yun139"
    display_name = "移动云盘"
    url_patterns = [r"yun\.139\.com", r"cai\.139\.com", r"caiyun\.139\.com"]
    requires_auth = True

    def default_headers(self):
        h = super().default_headers()
        auth = self.credential.get("authorization", "")
        cookie = self.credential.get("cookie", "")
        if auth:
            h["Authorization"] = auth
        if cookie:
            h["Cookie"] = cookie
        return h

    def resolve(self, share_url: str) -> ParseResult:
        if not self._has_credential("authorization", "cookie"):
            return self._err(share_url, "移动云盘需要配置 Authorization + Cookie")
        share_id = _extract_share(share_url)
        if not share_id:
            return self._err(share_url, "无法识别移动云盘分享链接")

        try:
            r = self._post(
                f"{API}/cgi-bin/get_share_content.cgi",
                json={"shareId": share_id, "start": 0, "count": 50},
            ).json()
        except Exception as e:
            return self._err(share_url, f"获取分享内容失败: {e}")
        items = r.get("list", []) or r.get("data", {}).get("list", [])
        if not items:
            return self._err(share_url, "分享无可用文件")

        first = items[0]
        fid = first.get("contentId") or first.get("fileId", "")
        fname = first.get("contentName") or first.get("name", "")
        fsize = self._human_size(first.get("size", 0))

        try:
            d = self._post(
                f"{API}/cgi-bin/get_share_file_url.cgi",
                json={"shareId": share_id, "contentId": fid},
            ).json()
        except Exception as e:
            return self._err(share_url, f"获取直链失败: {e}")
        durl = d.get("downloadUrl") or d.get("data", {}).get("downloadUrl", "")
        if not durl:
            return self._err(share_url, "未获取到下载直链")

        res = self._new_result(share_url, ok=True)
        res.file_name = fname
        res.file_size = fsize
        res.direct_url = durl
        res.raw_url = durl
        res.files = [{
            "name": it.get("contentName") or it.get("name", ""),
            "size": self._human_size(it.get("size", 0)),
            "id": it.get("contentId"),
        } for it in items]
        res.message = "解析成功"
        return res

    @staticmethod
    def _human_size(n):
        try:
            n = float(n)
        except (TypeError, ValueError):
            return ""
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if n < 1024:
                return f"{n:.2f} {unit}"
            n /= 1024
        return f"{n:.2f} PB"
