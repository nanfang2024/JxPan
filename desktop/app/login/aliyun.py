# -*- coding: utf-8 -*-
"""阿里云盘扫码登录（基于公开的 aliyundrive 设备授权流程）

流程：
  1. POST /adrive/v1.0/users/oauth/authorize 获取二维码
  2. 轮询 /adrive/v1.0/users/oauth/status
  3. 用 code 换 access_token，存为 Authorization 头
"""

import time

from .base import LoginBase, LoginState
from ..logger import get_logger

log = get_logger("aliyun-login")

API = "https://api.alipan.com"
CLIENT_ID = "76d17d6d31914d5d8d3a3a3a3a3a3a3a"  # 桌面端公开 client_id 示例


class AliyunLogin(LoginBase):
    display_name = "阿里云盘"
    disk_type = "aliyun"
    login_mode = "扫码"

    def _headers(self):
        return {"User-Agent": self._ua(),
                "Content-Type": "application/json",
                "Referer": "https://www.alipan.com/",
                "Origin": "https://www.alipan.com"}

    def begin(self, **kwargs) -> dict:
        url = f"{API}/adrive/v1.0/users/oauth/authorize"
        data = {"client_id": CLIENT_ID,
                "scopes": ["user:mobile", "file:all:rw"],
                "scope_overwrite": False}
        try:
            resp = self.session.post(url, json=data,
                                     timeout=self.timeout).json()
        except Exception as e:
            raise RuntimeError(f"请求二维码失败: {e}")
        if not resp.get("qrCodeUrl"):
            raise RuntimeError(f"未取到二维码: {resp}")
        self._context["qr_code_status_url"] = resp.get("qrCodeStatusUrl")
        self._context["redirect_uri"] = resp.get("redirectUri")
        return {"qr_base64": self._qr_to_base64(resp["qrCodeUrl"]),
                "hint": "请使用阿里云盘 APP 扫码并确认授权"}

    def poll(self) -> LoginState:
        url = self._context.get("qr_code_status_url")
        if not url:
            return LoginState(status="error", message="尚未发起登录")
        try:
            r = self.session.get(url, timeout=self.timeout).json()
        except Exception as e:
            return LoginState(status="error", message=str(e))
        status = r.get("status", "")
        if status == "CONFIRMED":
            code = r.get("code", "")
            if code:
                return self._exchange(code)
        if status == "EXPIRED":
            return LoginState(status="expired", message="二维码已过期")
        return LoginState(status="waiting")

    def _exchange(self, code) -> LoginState:
        url = f"{API}/adrive/v1.0/users/oauth/token"
        data = {"grant_type": "authorization_code",
                "code": code, "client_id": CLIENT_ID}
        try:
            r = self.session.post(url, json=data,
                                  timeout=self.timeout).json()
        except Exception as e:
            return LoginState(status="error", message=str(e))
        at = r.get("access_token", "")
        if not at:
            return LoginState(status="error",
                             message=r.get("message", "换 token 失败"))
        auth = f"Bearer {at}"
        self._context["credential"] = {"authorization": auth}
        return LoginState(status="confirmed", credential={"authorization": auth})
