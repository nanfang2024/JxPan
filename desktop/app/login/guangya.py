# -*- coding: utf-8 -*-
"""光鸭云盘登录（扫码 + 验证码双模式）

扫码：移植自 PyTool/光鸭云盘扫码登录.py（/v1/auth/device/code）
验证码：移植自 PyTool/光鸭云盘验证码登录.py
"""

import hashlib
import random
import string
import time

from .base import LoginBase, LoginState
from ..logger import get_logger

log = get_logger("guangya-login")


class GuangyaLogin(LoginBase):
    display_name = "光鸭云盘"
    disk_type = "guangya"
    login_mode = "扫码/验证码"

    BASE = "https://account.guangyapan.com"
    CLIENT_ID = "aMe-8VSlkrbQXpUR"

    def _headers(self):
        return {
            "Content-Type": "application/json;charset=UTF-8",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Origin": "https://www.guangyapan.com",
            "Referer": "https://www.guangyapan.com/",
            "User-Agent": self._ua(),
        }

    def _device_id(self):
        return hashlib.md5(str(random.random()).encode()).hexdigest()

    # ── 扫码模式 ──────────────────────────────────────
    def begin(self, mode: str = "qr", phone: str = "", **kwargs) -> dict:
        if mode == "sms":
            return self._begin_sms(phone)
        return self._begin_qr()

    def _begin_qr(self) -> dict:
        device_id = self._device_id()
        self._context["device_id"] = device_id
        url = f"{self.BASE}/v1/auth/device/code"
        data = {
            "client_id": self.CLIENT_ID, "device_id": device_id,
            "scope": "user profile sso offline access",
        }
        resp = self.session.post(url, headers=self._headers(),
                                 json=data, timeout=self.timeout).json()
        if not resp.get("verification_uri_complete"):
            raise RuntimeError(f"获取设备码失败: {resp}")
        self._context["device_code"] = resp.get("device_code")
        self._context["interval"] = resp.get("interval", 5)
        qr_url = resp["verification_uri_complete"]
        return {"qr_base64": self._qr_to_base64(qr_url),
                "hint": "请使用光鸭云盘 APP 扫码并确认登录"}

    def poll(self) -> LoginState:
        if "device_code" not in self._context:
            return LoginState(status="error", message="尚未发起登录")
        url = f"{self.BASE}/v1/auth/token"
        data = {
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            "device_code": self._context["device_code"],
            "client_id": self.CLIENT_ID,
            "device_id": self._context.get("device_id", ""),
        }
        try:
            resp = self.session.post(url, headers=self._headers(),
                                     json=data, timeout=self.timeout).json()
        except Exception as e:
            return LoginState(status="error", message=str(e))
        if resp.get("access_token"):
            cred = self._build_cred(resp)
            self._context["credential"] = cred
            return LoginState(status="confirmed", credential=cred)
        err = resp.get("error", "")
        if err in ("authorization_pending", "slow_down"):
            return LoginState(status="waiting")
        if err == "expired_token":
            return LoginState(status="expired", message="二维码已过期")
        if err:
            return LoginState(status="error", message=err)
        return LoginState(status="waiting")

    def _build_cred(self, resp: dict) -> dict:
        return {
            "access_token": resp.get("access_token", ""),
            "refresh_token": resp.get("refresh_token", ""),
            "device_id": self._context.get("device_id", ""),
            "token_expires_at": int(time.time()) + resp.get("expires_in", 7 * 86400),
        }

    # ── 验证码模式 ────────────────────────────────────
    def _begin_sms(self, phone: str) -> dict:
        if not phone:
            raise ValueError("请输入手机号（格式 +86 13800138000）")
        device_id = self._device_id()
        self._context["device_id"] = device_id
        self._context["phone"] = phone
        cap = self._captcha_init(phone, device_id)
        if not cap:
            raise RuntimeError("初始化验证码失败")
        self._context["captcha_token"] = cap
        vid = self._send_sms(phone, cap, device_id)
        if not vid:
            raise RuntimeError("发送验证码失败")
        self._context["verification_id"] = vid
        return {"qr_base64": None,
                "hint": f"验证码已发送至 {phone}，请输入收到的验证码"}

    def _captcha_init(self, phone, device_id):
        url = f"{self.BASE}/v1/shield/captcha/init"
        data = {"client_id": self.CLIENT_ID,
                "action": "POST:/v1/auth/verification",
                "device_id": device_id,
                "meta": {"phone_number": phone}}
        resp = self.session.post(url, headers=self._headers(),
                                 json=data, timeout=self.timeout).json()
        return resp.get("captcha_token")

    def _send_sms(self, phone, captcha_token, device_id):
        url = f"{self.BASE}/v1/auth/verification"
        h = self._headers()
        h["x-captcha-token"] = captcha_token
        data = {"phone_number": phone, "target": "ANY",
                "client_id": self.CLIENT_ID}
        resp = self.session.post(url, headers=h, json=data,
                                timeout=self.timeout).json()
        return resp.get("verification_id")

    def verify_sms(self, code: str) -> LoginState:
        vid = self._context.get("verification_id")
        cap = self._context.get("captcha_token")
        phone = self._context.get("phone")
        if not (vid and cap and phone):
            return LoginState(status="error", message="验证码会话不存在")
        url = f"{self.BASE}/v1/auth/verification/verify"
        data = {"verification_id": vid, "verification_code": code,
                "client_id": self.CLIENT_ID}
        resp = self.session.post(url, headers=self._headers(),
                                json=data, timeout=self.timeout).json()
        vt = resp.get("verification_token")
        if not vt:
            return LoginState(status="error",
                             message=resp.get("message", "验证码错误"))
        url = f"{self.BASE}/v1/auth/signin"
        h = self._headers()
        h["x-captcha-token"] = cap
        data = {"verification_code": code, "verification_token": vt,
                "username": phone, "client_id": self.CLIENT_ID}
        resp = self.session.post(url, headers=h, json=data,
                                 timeout=self.timeout).json()
        if not resp.get("access_token"):
            return LoginState(status="error",
                             message=resp.get("message", "登录失败"))
        cred = {
            "access_token": resp["access_token"],
            "refresh_token": resp.get("refresh_token", ""),
            "device_id": self._context.get("device_id", ""),
            "token_expires_at": int(time.time()) + resp.get("expires_in", 7 * 86400),
        }
        self._context["credential"] = cred
        return LoginState(status="confirmed", credential=cred)
