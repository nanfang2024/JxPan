# -*- coding: utf-8 -*-
"""UC 网盘扫码登录（移植自 PyTool/UC网盘扫码登录.py）"""

import time
from urllib.parse import quote
import uuid

from .base import LoginBase, LoginState
from ..logger import get_logger

log = get_logger("uc-login")


class UCLogin(LoginBase):
    display_name = "UC网盘"
    disk_type = "uc"
    login_mode = "扫码"

    CLIENT_ID = "381"

    def _headers(self):
        return {
            "accept": "application/json, text/plain, */*",
            "content-type": "application/x-www-form-urlencoded",
            "origin": "https://drive.uc.cn",
            "referer": "https://drive.uc.cn/",
            "user-agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36 Edg/146.0.0.0"
            ),
        }

    def _ts(self):
        return str(int(time.time() * 1000))

    def begin(self, **kwargs) -> dict:
        url = "https://api.open.uc.cn/cas/ajax/getTokenForQrcodeLogin"
        params = {"__dt": "792565", "__t": self._ts()}
        data = {"client_id": self.CLIENT_ID, "v": "1.2", "request_id": self._ts()}
        resp = self.session.post(url, params=params, data=data,
                                headers=self._headers(),
                                timeout=self.timeout).json()
        if resp.get("status") != 2000000:
            raise RuntimeError(f"获取Token失败: {resp}")
        token = resp["data"]["members"]["token"]
        self._context["token"] = token
        uc_param = "dsdnfrpfbivesscpgimibtbmnijblauputogpintnwktprchmt"
        uc_biz = quote("S:custom|C:titlebar_fix")
        qr_url = (
            f"https://su.uc.cn/1_n0ZCv?uc_param_str={uc_param}"
            f"&token={token}&client_id={self.CLIENT_ID}&uc_biz_str={uc_biz}"
        )
        return {"qr_base64": self._qr_to_base64(qr_url),
                "hint": "请使用手机 UC 浏览器扫码并确认登录"}

    def poll(self) -> LoginState:
        token = self._context.get("token")
        if not token:
            return LoginState(status="error", message="尚未发起登录")
        url = "https://api.open.uc.cn/cas/ajax/getServiceTicketByQrcodeToken"
        data = {"client_id": self.CLIENT_ID, "v": "1.2",
                "request_id": self._ts(), "token": token}
        try:
            resp = self.session.post(url, data=data, headers=self._headers(),
                                     timeout=self.timeout).json()
        except Exception as e:
            return LoginState(status="error", message=str(e))
        status = resp.get("status")
        if status == 2000000:
            members = resp.get("data", {}).get("members", {})
            ticket = members.get("ticket") or members.get("service_ticket")
            if ticket:
                return self._exchange(ticket)
            return LoginState(status="waiting")
        if status == 50004001:
            return LoginState(status="waiting")
        if status == 50004002:
            return LoginState(status="expired", message="二维码已过期")
        return LoginState(status="waiting")

    def _exchange(self, ticket) -> LoginState:
        fast_url = "https://fast.uc.cn/api/info?fr=pc&pr=UCBrowser"
        fast_headers = {
            "accept": "application/json, text/plain, */*",
            "content-type": "application/json",
            "origin": "https://fast.uc.cn",
            "referer": "https://fast.uc.cn/",
            "user-agent": self._headers()["user-agent"],
        }
        try:
            self.session.post(fast_url, headers=fast_headers,
                              json={"st": ticket}, timeout=15)
        except Exception as e:
            log.warning(f"fast.uc.cn 异常: {e}")

        callbacks = [
            f"https://drive.uc.cn/api/v1/sso/callback?ticket={ticket}",
            f"https://broccoli.uc.cn/api/v1/sso/callback?ticket={ticket}",
        ]
        for cb in callbacks:
            try:
                self.session.get(cb, headers=self._headers(),
                                 allow_redirects=True, timeout=15)
                cookies = self.session.cookies.get_dict()
                if cookies:
                    cookie_str = "; ".join(f"{k}={v}" for k, v in cookies.items())
                    self._context["credential"] = {"cookie": cookie_str}
                    return LoginState(status="confirmed",
                                      credential={"cookie": cookie_str})
            except Exception as e:
                log.warning(f"回调失败 {cb}: {e}")
        return LoginState(status="error", message="未取到 Cookie")
