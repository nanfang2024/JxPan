# -*- coding: utf-8 -*-
"""UC 网盘解析器

实现说明：
  UC 与夸克同源（UCP 框架），API 路径结构相近，端点域名换为 drive.uc.cn 体系。
  Cookie 复用扫码登录产物。
"""

import re
import urllib.parse

from .base import BaseParser, ParseResult
from .registry import register_parser
from ..logger import get_logger

log = get_logger("uc")

API_BASE = "https://pc-api.uc.cn"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36 Edg/146.0.0.0"
)


def _extract_share(url: str):
    m = re.search(r"/s/([0-9a-zA-Z]+)", url)
    if not m:
        return None
    pw = None
    pm = re.search(r"password=([^&\s]+)", url, re.IGNORECASE)
    if pm:
        pw = urllib.parse.unquote(pm.group(1))
    return m.group(1), pw


@register_parser
class UCParser(BaseParser):
    disk_type = "uc"
    display_name = "UC网盘"
    url_patterns = [r"drive\.uc\.cn/s/", r"fast\.uc\.cn/s/", r"drive\.uc\.cn/#/"]
    requires_auth = True

    def default_headers(self):
        h = super().default_headers()
        h.update({
            "User-Agent": UA,
            "Referer": "https://drive.uc.cn/",
            "Origin": "https://drive.uc.cn",
        })
        return h

    def _apply_cookie(self):
        cookie = self.credential.get("cookie", "")
        if cookie:
            self.session.headers["Cookie"] = cookie

    def resolve(self, share_url: str) -> ParseResult:
        self._apply_cookie()
        sp = _extract_share(share_url)
        if not sp:
            return self._err(share_url, "无法识别 UC 分享链接")
        share_id, pwd = sp

        stoken = self._get_stoken(share_id, pwd)
        if not stoken:
            return self._err(share_url, "获取 stoken 失败")
        detail = self._detail(share_id, stoken)
        if not detail:
            return self._err(share_url, "获取文件详情失败")
        items = detail.get("list", [])
        if not items:
            return self._err(share_url, "分享无可用文件")

        first = items[0]
        fid = first.get("fid", "")
        fname = first.get("file_name", "")
        fsize = self._human_size(first.get("size", 0))

        durl = self._download(fid, stoken)
        if not durl:
            return self._err(share_url, "获取下载直链失败，Cookie 可能失效")

        r = self._new_result(share_url, ok=True)
        r.file_name = fname
        r.file_size = fsize
        r.direct_url = durl
        r.raw_url = durl
        r.files = [{
            "name": it.get("file_name", ""),
            "size": self._human_size(it.get("size", 0)),
            "fid": it.get("fid", ""),
            "is_dir": it.get("dir", False),
        } for it in items]
        r.message = "解析成功"
        return r

    def _get_stoken(self, share_id, pwd):
        url = f"{API_BASE}/1/clouddrive/share/sharepage/token?pr=UCBrowser&fr=pc"
        payload = {"share_id": share_id, "passcode": pwd or ""}
        try:
            resp = self._post(url, json=payload).json()
            if resp.get("code") == 0 or resp.get("status") == 200:
                return resp.get("data", {}).get("stoken")
            log.warning(f"stoken 接口返回: {resp}")
        except Exception as e:
            log.exception(f"get_stoken 异常: {e}")
        return None

    def _detail(self, share_id, stoken):
        url = f"{API_BASE}/1/clouddrive/share/sharepage/detail"
        params = {
            "pr": "UCBrowser", "fr": "pc",
            "share_id": share_id, "stoken": stoken,
            "pdir_fid": "0", "force": 0, "_page": 1, "_size": 50,
        }
        try:
            resp = self._get(url, params=params).json()
            if resp.get("code") == 0 or resp.get("status") == 200:
                return resp.get("data", {})
            log.warning(f"detail 接口返回: {resp}")
        except Exception as e:
            log.exception(f"detail 异常: {e}")
        return None

    def _download(self, fid, stoken):
        url = f"{API_BASE}/1/clouddrive/share/sharepage/download?pr=UCBrowser&fr=pc"
        payload = {"fid": [fid], "stoken": stoken}
        try:
            resp = self._post(url, json=payload).json()
            if resp.get("code") == 0 or resp.get("status") == 200:
                return resp.get("data", {}).get("download_url", "")
            log.warning(f"download 接口返回: {resp}")
        except Exception as e:
            log.exception(f"download 异常: {e}")
        return None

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
