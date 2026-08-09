# -*- coding: utf-8 -*-
"""天翼云盘解析器

实现说明：基于天翼家庭云 / 个人云公开 API。
  share 模式：/api/open/share/getShareInfo + getShareFileList，
  下载：/api/open/share/getShareFileDownloadUrl。
"""

import re
import urllib.parse

from .base import BaseParser, ParseResult
from .registry import register_parser
from ..logger import get_logger

log = get_logger("cloud189")

API = "https://cloud.189.cn/api"


def _extract_share(url: str):
    m = re.search(r"/([0-9]+)(?:\.share|\?|/|$)", url)
    if not m:
        m = re.search(r"/t/([0-9a-zA-Z]+)", url)
    if not m:
        return None
    pw = None
    pm = re.search(r"password=([A-Za-z0-9]+)", url, re.IGNORECASE)
    if pm:
        pw = pm.group(1)
    return m.group(1), pw


@register_parser
class Cloud189Parser(BaseParser):
    disk_type = "cloud189"
    display_name = "天翼云盘"
    url_patterns = [r"cloud\.189\.cn/t/", r"cloud\.189\.cn"]
    requires_auth = True

    def default_headers(self):
        h = super().default_headers()
        token = self.credential.get("access_token", "")
        if token:
            h["Authorization"] = token if token.startswith("Bearer") else token
        return h

    def resolve(self, share_url: str) -> ParseResult:
        sp = _extract_share(share_url)
        if not sp:
            return self._err(share_url, "无法识别天翼云盘分享链接")
        share_id, pwd = sp

        try:
            r = self._get(
                f"{API}/open/share/getShareInfo.action",
                params={"shareId": share_id, "sharePwd": pwd or ""},
            ).json()
        except Exception as e:
            return self._err(share_url, f"获取分享信息失败: {e}")
        if r.get("errorCode"):
            return self._err(share_url, f"分享信息错误: {r.get('errorMsg')}")

        try:
            fl = self._get(
                f"{API}/open/share/getShareFileList.action",
                params={"shareId": share_id, "fileId": "-1",
                        "pageNum": 1, "pageSize": 100},
            ).json()
        except Exception as e:
            return self._err(share_url, f"获取文件列表失败: {e}")
        items = fl.get("fileListAO", {}).get("fileList", []) or \
            fl.get("fileList", [])
        if not items:
            return self._err(share_url, "分享无可用文件")

        first = items[0]
        fid = first.get("id") or first.get("fileId", "")
        fname = first.get("name", "")
        fsize = self._human_size(first.get("size", 0))

        try:
            d = self._get(
                f"{API}/open/share/getShareFileDownloadUrl.action",
                params={"shareId": share_id, "fileId": fid},
            ).json()
        except Exception as e:
            return self._err(share_url, f"获取直链失败: {e}")
        durl = d.get("fileDownloadUrl", "")
        if not durl:
            return self._err(share_url, "未获取到下载直链")

        res = self._new_result(share_url, ok=True)
        res.file_name = fname
        res.file_size = fsize
        res.direct_url = durl
        res.raw_url = durl
        res.files = [{
            "name": it.get("name", ""),
            "size": self._human_size(it.get("size", 0)),
            "id": it.get("id") or it.get("fileId"),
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
