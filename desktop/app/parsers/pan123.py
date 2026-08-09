# -*- coding: utf-8 -*-
"""123云盘解析器（需 Token）

实现说明：基于 123云盘公开 API。分享解析走 /api/v1/share/...
"""

import re

from .base import BaseParser, ParseResult
from .registry import register_parser
from ..logger import get_logger

log = get_logger("pan123")

API = "https://www.123pan.com"


def _extract_share(url: str):
    m = re.search(r"/s/([A-Za-z0-9_-]+)", url)
    if not m:
        return None
    pw = None
    pm = re.search(r"password=([^&\s]+)", url, re.IGNORECASE)
    if pm:
        pw = pm.group(1)
    return m.group(1), pw


@register_parser
class Pan123Parser(BaseParser):
    disk_type = "pan123"
    display_name = "123云盘"
    url_patterns = [r"123pan\.com/s/", r"123pan\.cn/s/"]
    requires_auth = True

    def default_headers(self):
        h = super().default_headers()
        token = self.credential.get("token", "")
        if token:
            h["Authorization"] = f"Bearer {token}"
        h["Referer"] = "https://www.123pan.com/"
        h["Origin"] = "https://www.123pan.com"
        h["App-Version"] = "100"
        return h

    def resolve(self, share_url: str) -> ParseResult:
        if not self._has_credential("token"):
            return self._err(share_url, "123云盘需要配置 Token（环境变量 PAN123_TOKEN）")
        sp = _extract_share(share_url)
        if not sp:
            return self._err(share_url, "无法识别 123 分享链接")
        share_key, pwd = sp

        try:
            r = self._post(
                f"{API}/api/v1/share/get?limit=200&next=1&orderBy=&orderDirection=asc",
                json={"shareKey": share_key, "SharePwd": pwd or ""},
            ).json()
        except Exception as e:
            return self._err(share_url, f"获取分享信息失败: {e}")

        if r.get("code") != 0:
            return self._err(share_url, f"分享接口返回: {r.get('message')}")
        data = r.get("data", {})
        file_list = data.get("InfoList", [])
        if not file_list:
            return self._err(share_url, "分享无可用文件")

        first = file_list[0]
        file_id = first.get("FileId")
        etag = first.get("Etag") or ""
        size = first.get("Size", 0)
        fname = first.get("FileName", "")

        try:
            d = self._post(
                f"{API}/api/v1/share/download/info",
                json={"shareKey": share_key, "SharePwd": pwd or "",
                      "FileID": file_id, "Etag": etag, "S3keyFlag": ""},
            ).json()
        except Exception as e:
            return self._err(share_url, f"获取直链失败: {e}")

        if d.get("code") != 0:
            return self._err(share_url, f"下载接口返回: {d.get('message')}")
        durl = d.get("data", {}).get("DownloadUrl", "")

        res = self._new_result(share_url, ok=True)
        res.file_name = fname
        res.file_size = self._human_size(size)
        res.direct_url = durl
        res.raw_url = durl
        res.files = [{
            "name": it.get("FileName", ""),
            "size": self._human_size(it.get("Size", 0)),
            "file_id": it.get("FileId"),
        } for it in file_list]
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
