# -*- coding: utf-8 -*-
"""光鸭云盘解析器

实现说明：基于光鸭云盘公开 API。login_json 形如
{access_token, refresh_token, device_id, token_expires_at}。
"""

import json
import re
import time

from .base import BaseParser, ParseResult
from .registry import register_parser
from ..logger import get_logger

log = get_logger("guangya")

API = "https://api.guangyapan.com"


def _extract_share(url: str):
    m = re.search(r"/s/([A-Za-z0-9]+)", url)
    if not m:
        return None
    return m.group(1)


@register_parser
class GuangyaParser(BaseParser):
    disk_type = "guangya"
    display_name = "光鸭云盘"
    url_patterns = [r"guangyapan\.com/s/", r"guangyapan\.com/"]
    requires_auth = True

    def _load_login(self):
        raw = self.credential.get("login_json", "")
        if not raw:
            return {}
        if isinstance(raw, dict):
            return raw
        try:
            return json.loads(raw)
        except Exception:
            return {}

    def default_headers(self):
        h = super().default_headers()
        info = self._load_login()
        at = info.get("access_token", "")
        if at:
            h["Authorization"] = f"Bearer {at}"
        return h

    def resolve(self, share_url: str) -> ParseResult:
        info = self._load_login()
        if not info.get("access_token"):
            return self._err(share_url, "光鸭云盘未配置登录信息（GY_Login）")
        if info.get("token_expires_at") and info["token_expires_at"] < time.time():
            return self._err(share_url, "光鸭登录信息已过期，请重新扫码/验证码登录")
        share_id = _extract_share(share_url)
        if not share_id:
            return self._err(share_url, "无法识别光鸭分享链接")

        try:
            r = self._get(f"{API}/v1/share/{share_id}").json()
        except Exception as e:
            return self._err(share_url, f"请求分享信息失败: {e}")
        if r.get("code") not in (0, 200):
            return self._err(share_url, f"分享接口返回: {r.get('message')}")

        data = r.get("data", {})
        files = data.get("files", [])
        if not files and data.get("file"):
            files = [data["file"]]
        if not files:
            return self._err(share_url, "分享无可用文件")

        first = files[0]
        fid = first.get("id") or first.get("file_id") or ""
        fname = first.get("name") or first.get("file_name", "")
        fsize = first.get("size", 0)

        try:
            d = self._get(f"{API}/v1/share/{share_id}/download",
                          params={"file_id": fid}).json()
        except Exception as e:
            return self._err(share_url, f"获取直链失败: {e}")
        durl = d.get("data", {}).get("download_url") or d.get("data", {}).get("url", "")

        res = self._new_result(share_url, ok=True)
        res.file_name = fname
        res.file_size = self._human_size(fsize)
        res.direct_url = durl
        res.raw_url = durl
        res.files = [{
            "name": it.get("name", ""),
            "size": self._human_size(it.get("size", 0)),
            "id": it.get("id"),
        } for it in files]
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
