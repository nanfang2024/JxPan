# -*- coding: utf-8 -*-
"""夸克网盘扫码登录（移植自 PyTool/夸克网盘扫码登录.py）"""

import uuid

from .base import LoginBase, LoginState
from ..logger import get_logger

log = get_logger("quark-login")


class QuarkLogin(LoginBase):
    display_name = "夸克网盘"
    disk_type = "quark"
    login_mode = "扫码"

    CLIENT_ID = "532"

    def _headers(self):
        return {
            "User-Agent": self._ua(),
            "Accept": "application/json, text/plain, */*",
            "Referer": "https://pan.quark.cn/",
            "Origin": "https://pan.quark.cn",
        }

    def _req_id(self):
        return str(uuid.uuid4()).replace("-", "")

    def begin(self, **kwargs) -> dict:
        url = "https://uop.quark.cn/cas/ajax/getTokenForQrcodeLogin"
        params = {"client_id": self.CLIENT_ID, "v": "1.2", "request_id": self._req_id()}
        resp = self.session.get(url, params=params, headers=self._headers(),
                                timeout=self.timeout).json()
        if resp.get("status") != 2000000:
            raise RuntimeError(f"获取Token失败: {resp}")
        token = resp["data"]["members"]["token"]
        self._context["token"] = token
        qr_url = (
            f"https://su.quark.cn/4_eMHBJ?token={token}"
            f"&client_id={self.CLIENT_ID}&ssb=weblogin&uc_param_str="
            f"&uc_biz_str=S%3Acustom%7COPT%3ASAREA%400%7COPT%3AIMMERSIVE%401"
            f"%7COPT%3ABACK_BTN_STYLE%400"
        )
        return {"qr_base64": self._qr_to_base64(qr_url),
                "hint": "请使用手机夸克 APP 扫码并确认登录"}

    def poll(self) -> LoginState:
        token = self._context.get("token")
        if not token:
            return LoginState(status="error", message="尚未发起登录")
        url = "https://uop.quark.cn/cas/ajax/getServiceTicketByQrcodeToken"
        params = {"client_id": self.CLIENT_ID, "v": "1.2",
                  "token": token, "request_id": self._req_id()}
        try:
            resp = self.session.get(url, params=params, headers=self._headers(),
                                    timeout=self.timeout).json()
        except Exception as e:
            return LoginState(status="error", message=str(e))
        status = resp.get("status")
        if status == 2000000:
            members = resp.get("data", {}).get("members", {})
            ticket = members.get("service_ticket") or members.get("ticket")
            if ticket:
                return self._exchange(ticket)
            return LoginState(status="waiting")
        if status == 50004001:
            return LoginState(status="waiting")
        if status == 50004002:
            return LoginState(status="expired", message="二维码已过期")
        return LoginState(status="waiting")

    def _exchange(self, ticket) -> LoginState:
        url = f"https://pan.quark.cn/account/info?st={ticket}&lw=scan"
        try:
            self.session.get(url, headers=self._headers(),
                             allow_redirects=True, timeout=self.timeout)
        except Exception as e:
            log.warning(f"回调失败: {e}")
        cookies = self.session.cookies.get_dict()
        key = {"__pus", "__kp", "__kps", "__ktd", "__uid"}
        if key & set(cookies):
            cookie_str = "; ".join(f"{k}={v}" for k, v in cookies.items())
            self._context["credential"] = {"cookie": cookie_str}
            return LoginState(status="confirmed", credential={"cookie": cookie_str})
        return LoginState(status="error", message="回调成功但未取到核心 Cookie")
