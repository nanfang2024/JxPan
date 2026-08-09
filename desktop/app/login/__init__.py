# -*- coding: utf-8 -*-
"""登录模块统一接口"""

from .base import LoginBase, LoginState
from .quark import QuarkLogin
from .uc import UCLogin
from .guangya import GuangyaLogin
from .cloud189 import Cloud189Login
from .aliyun import AliyunLogin

LOGINERS = {
    "quark": QuarkLogin,
    "uc": UCLogin,
    "guangya": GuangyaLogin,
    "cloud189": Cloud189Login,
    "aliyun": AliyunLogin,
}


def get_loginer(disk_type: str) -> LoginBase | None:
    cls = LOGINERS.get(disk_type)
    return cls() if cls else None


def list_loginers() -> list[tuple[str, str, str]]:
    """返回 [(disk_type, 显示名, 登录方式描述)]"""
    return [(dt, cls.display_name, cls.login_mode) for dt, cls in LOGINERS.items()]
