# -*- coding: utf-8 -*-
"""天翼云盘扫码登录（移植自 PyTool/天翼云盘扫码登录.py）

流程：
  1. unifyLoginForPC 取 lt / paramId / reqId / captchaToken
  2. createQrcodeLoginScanPro 获取二维码 UUID
  3. queryQrcodeLoginScanEvent 轮询状态
  4. redirectUrl 换 Session
  5. 获取 Open API AccessToken
"""

import re
import random
import time
from urllib.parse import urlparse, parse_qs

from .base import LoginBase, LoginState
from ..logger import get_logger

log = get_logger("cloud189-login")

APP_BASE = "https://api.cloud.189.cn"
WEB_BASE = "https://cloud.189.cn/api"
AUTH_BASE = "https://open.e.189.cn"
APP_ID = "8025431004"
CLIENT_TYPE = "TELEPC"
VERSION = "6.2"
CHANNEL_ID = "web_cloud.189.cn"
RETURN_URL = "https://m.cloud.189.cn/zhuanti/2020/loginErrorPc/index.html"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36 Edg/147.0.0.0")


class Cloud189Login(LoginBase):
    display_name = "天翼云盘"
    disk_type = "cloud189"
    login_mode = "扫码"

    def _headers(self):
        return {"User-Agent": UA, "Accept": "*/*",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}

    def begin(self, **kwargs) -> dict:
        self.session.headers.update(self._headers())
        lt = req_id = param_id = captcha = ""
        try:
            entry = f"{WEB_BASE}/portal/unifyLoginForPC.action"
            params = {"appId": APP_ID, "clientType": "10020",
                      "returnURL": RETURN_URL,
                      "timeStamp": str(int(time.time() * 1000))}
            html = self.session.get(entry, params=params, timeout=20).text
            m = re.findall(r'lt\s*=\s*"([A-F0-9]{16,})"', html)
            if m:
                lt = m[0]
            m = re.findall(r'paramId\s*=\s*"([^"]+)"', html)
            if m:
                param_id = m[0]
            m = re.findall(r'reqId\s*=\s*"([^"]+)"', html)
            if m:
                req_id = m[0]
            m = re.findall(r"'captchaToken'\s+value='([^']+)'", html)
            if m:
                captcha = m[0]
        except Exception as e:
            raise RuntimeError(f"访问登录页失败: {e}")

        if not lt:
            try:
                lp = f"{AUTH_BASE}/api/logbox/separate/web/index.html?appId={APP_ID}"
                cur = self.session.get(lp, timeout=20).url
                qs = parse_qs(urlparse(cur).query)
                lt = qs.get("lt", [""])[0]
                req_id = qs.get("reqId", [""])[0]
                param_id = qs.get("paramId", [""])[0]
            except Exception as e:
                raise RuntimeError(f"备用方式取参数失败: {e}")

        if not lt:
            raise RuntimeError("未获取到 lt 参数")

        self._context.update({"lt": lt, "reqId": req_id,
                              "paramId": param_id, "captcha": captcha})

        uuid_val = self._create_qrcode(lt, req_id, param_id, captcha)
        if not uuid_val:
            raise RuntimeError("获取二维码 UUID 失败")
        self._context["uuid"] = uuid_val
        qr_url = f"https://open.e.189.cn/api/box/qrcodeLogin.do?uuid={uuid_val}"
        return {"qr_base64": self._qr_to_base64(qr_url),
                "hint": "请使用天翼云盘 APP 扫码并确认登录"}

    def _create_qrcode(self, lt, req_id, param_id, captcha):
        url = f"{AUTH_BASE}/api/logbox/separate/web/createQrcodeLoginScanPro.do"
        data = {"appId": APP_ID, "lt": lt, "reqId": req_id,
                "paramId": param_id, "captchaToken": captcha or "",
                "clientType": "10020", "returnURL": RETURN_URL}
        try:
            resp = self.session.post(url, data=data, timeout=20).json()
            return resp.get("data", {}).get("uuid") or resp.get("uuid")
        except Exception as e:
            log.exception(f"createQrcode 异常: {e}")
        return None

    def poll(self) -> LoginState:
        uuid_val = self._context.get("uuid")
        if not uuid_val:
            return LoginState(status="error", message="尚未发起登录")
        url = f"{AUTH_BASE}/api/logbox/separate/web/queryQrcodeLoginScanEvent.do"
        data = {"appId": APP_ID, "uuid": uuid_val}
        try:
            resp = self.session.post(url, data=data, timeout=20).json()
        except Exception as e:
            return LoginState(status="error", message=str(e))
        data_obj = resp.get("data", {})
        status = str(data_obj.get("status", resp.get("status", "")))
        if status in ("0", "SCAN_SUCCESS", "CONFIRM"):
            redirect = data_obj.get("redirectUrl") or resp.get("redirectUrl")
            if redirect:
                return self._exchange(redirect)
        if status in ("-1", "EXPIRED"):
            return LoginState(status="expired", message="二维码已过期")
        return LoginState(status="waiting")

    def _exchange(self, redirect_url) -> LoginState:
        try:
            self.session.get(redirect_url, allow_redirects=True, timeout=20)
        except Exception as e:
            log.warning(f"redirect 失败: {e}")
        cookies = self.session.cookies.get_dict()
        session_key = cookies.get("SESSION") or cookies.get("sessionKey", "")
        try:
            r = self.session.get(
                f"{APP_BASE}/portal/getAccessToken.action",
                params={"sessionId": session_key},
                timeout=20,
            ).json()
            at = r.get("accessToken", "")
            if at:
                self._context["credential"] = {"access_token": at}
                return LoginState(status="confirmed",
                                 credential={"access_token": at})
        except Exception as e:
            log.exception(f"getAccessToken 异常: {e}")
        if session_key:
            cred = {"access_token": session_key}
            self._context["credential"] = cred
            return LoginState(status="confirmed", credential=cred)
        return LoginState(status="error", message="未取到 AccessToken")
