# -*- coding: utf-8 -*-
"""凭据字段适配：登录返回的 dict -> Config 存储字段"""

import json


def cred_to_storage(disk_type: str, cred: dict) -> dict:
    """把登录器返回的凭据转为 Config.set_credential 所需字段"""
    if not cred:
        return {}
    if disk_type == "quark":
        return {"cookie": cred.get("cookie", "")}
    if disk_type == "uc":
        return {"cookie": cred.get("cookie", "")}
    if disk_type == "cloud189":
        return {"access_token": cred.get("access_token", "")}
    if disk_type == "aliyun":
        return {"authorization": cred.get("authorization", "")}
    if disk_type == "guangya":
        login_json = cred if isinstance(cred, dict) else {}
        return {"login_json": json.dumps(login_json, ensure_ascii=False)}
    return {}
