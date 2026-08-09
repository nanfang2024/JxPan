# -*- coding: utf-8 -*-
"""登录基类：统一接口约定

子类需实现：
  - begin()       : 发起登录，返回二维码图片(base64 PNG) 或 None（验证码登录）
  - poll()        : 单次轮询，返回 LoginState
  - finalize()    : 登录成功后取回凭据 dict（供解析器使用）
"""

import base64
from io import BytesIO
from dataclasses import dataclass

import requests
import qrcode

from ..logger import get_logger

log = get_logger("login")


@dataclass
class LoginState:
    status: str = "waiting"  # waiting / confirmed / expired / error
    message: str = ""
    credential: dict | None = None


class LoginBase:
    display_name: str = ""
    disk_type: str = ""
    login_mode: str = ""  # "扫码" / "验证码" / "Token"

    def __init__(self):
        self.session = requests.Session()
        self.timeout = 20
        self._context: dict = {}

    def _ua(self):
        return (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        )

    def begin(self, **kwargs) -> dict:
        """返回 {'qr_base64': ..., 'hint': '...'} 或 raise NotImplementedError"""
        raise NotImplementedError

    def poll(self) -> LoginState:
        raise NotImplementedError

    def finalize(self) -> dict | None:
        """返回解析器所需的凭据字段 dict"""
        return self._context.get("credential")

    def _qr_to_base64(self, text: str) -> str:
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=2,
        )
        qr.add_data(text)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buf = BytesIO()
        img.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode("ascii")
