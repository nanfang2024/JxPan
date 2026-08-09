# -*- coding: utf-8 -*-
"""阿里云盘解析器

实现说明：基于阿里云盘公开 API（api.aliyundrive.com / api.alipan.com）。
  分享解析：share/get_share_link + share/get_file_list，再 abytes_finstoken /
  /file/download 换直链。Authorization 头为登录令牌。
"""

import re

from .base import BaseParser, ParseResult
from .registry import register_parser
from ..logger import get_logger

log = get_logger("aliyun")

API = "https://api.alipan.com"


def _extract_share(url: str):
    m = re.search(r"/s/([A-Za-z0-9]+)", url)
    if not m:
        return None
    pw = None
    pm = re.search(r"pwd=([A-Za-z0-9]+)", url, re.IGNORECASE)
    if pm:
        pw = pm.group(1)
    return m.group(1), pw


@register_parser
class AliyunParser(BaseParser):
    disk_type = "aliyun"
    display_name = "阿里云盘"
    url_patterns = [
        r"alipan\.com/s/", r"aliyundrive\.com/s/",
        r"alipan\.com", r"aliyundrive\.com",
    ]
    requires_auth = True

    def default_headers(self):
        h = super().default_headers()
        auth = self.credential.get("authorization", "")
        if auth:
            h["Authorization"] = auth if auth.startswith("Bearer") else auth
        h["Referer"] = "https://www.alipan.com/"
        h["Origin"] = "https://www.alipan.com"
        h["Content-Type"] = "application/json"
        return h

    def resolve(self, share_url: str) -> ParseResult:
        if not self._has_credential("authorization"):
            return self._err(share_url, "阿里云盘需要配置 Authorization Token")
        sp = _extract_share(share_url)
        if not sp:
            return self._err(share_url, "无法识别阿里云盘分享链接")
        share_id, pwd = sp

        try:
            r = self._post(
                f"{API}/adrive/v1.0/share/get_share_link",
                json={"share_id": share_id, "share_pwd": pwd or ""},
            ).json()
        except Exception as e:
            return self._err(share_url, f"请求分享信息失败: {e}")
        if not r.get("share_id"):
            return self._err(share_url, f"分享接口返回: {r.get('message', '')}")

        try:
            fl = self._post(
                f"{API}/adrive/v1.0/share/get_file_list",
                json={"share_id": share_id, "limit": 100,
                      "order_by": "name", "order_direction": "ASC",
                      "parent_file_id": "root"},
            ).json()
        except Exception as e:
            return self._err(share_url, f"获取文件列表失败: {e}")
        items = fl.get("items", [])
        if not items:
            return self._err(share_url, "分享无可用文件")

        first = next((it for it in items if it.get("type") == "file"), items[0])
        fid = first.get("file_id", "")
        fname = first.get("name", "")
        fsize = self._human_size(first.get("size", 0))

        try:
            d = self._post(
                f"{API}/adrive/v1.0/share/get_file_download_url",
                json={"share_id": share_id, "file_id": fid},
            ).json()
        except Exception as e:
            return self._err(share_url, f"获取直链失败: {e}")
        durl = d.get("download_url", "")
        if not durl:
            return self._err(share_url, "未获取到下载直链，Token 可能失效")

        res = self._new_result(share_url, ok=True)
        res.file_name = fname
        res.file_size = fsize
        res.direct_url = durl
        res.raw_url = durl
        res.files = [{
            "name": it.get("name", ""),
            "size": self._human_size(it.get("size", 0)),
            "file_id": it.get("file_id"),
            "type": it.get("type"),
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
