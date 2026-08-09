# -*- coding: utf-8 -*-
"""配置管理：本地 JSON 持久化，敏感字段 AES 加密"""

import json
import os
import time
from typing import Any

from . import crypto
from .logger import get_logger

log = get_logger("config")


DEFAULT_CREDENTIALS = {
    "aliyun": {"authorization": ""},
    "quark": {"cookie": ""},
    "uc": {"cookie": ""},
    "yun139": {"authorization": "", "cookie": ""},
    "cloud189": {"access_token": ""},
    "pan123": {"token": ""},
    "guangya": {"login_json": ""},
    "feijipan": {"account": "", "password": ""},
}


class Config:
    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        os.makedirs(self.base_dir, exist_ok=True)
        self.cfg_path = os.path.join(self.base_dir, "config.json")
        self.cred_path = os.path.join(self.base_dir, "credentials.enc")
        self._cfg: dict[str, Any] = {}
        self._passphrase = "jxpan-desktop"
        self.load()

    def set_passphrase(self, p: str):
        if p:
            self._passphrase = p

    def load(self):
        if os.path.exists(self.cfg_path):
            try:
                with open(self.cfg_path, "r", encoding="utf-8") as f:
                    self._cfg = json.load(f)
            except Exception as e:
                log.error(f"读取配置失败: {e}")
                self._cfg = {}
        self._cfg.setdefault("credentials", dict(DEFAULT_CREDENTIALS))
        self._cfg.setdefault("preferences", {})
        self._cfg.setdefault("stats", {"total": 0, "success": 0, "fail": 0})
        self._cfg.setdefault("created_at", int(time.time()))

        if os.path.exists(self.cred_path):
            try:
                with open(self.cred_path, "r", encoding="utf-8") as f:
                    enc = f.read().strip()
                if enc:
                    data = crypto.decrypt_dict(enc, self._passphrase)
                    stored = data.get("credentials", {})
                    merged = dict(DEFAULT_CREDENTIALS)
                    for k, v in stored.items():
                        if isinstance(v, dict):
                            merged[k] = {**merged.get(k, {}), **v}
                    self._cfg["credentials"] = merged
            except Exception as e:
                log.warning(f"解密凭据失败，将重置: {e}")
                self._cfg["credentials"] = dict(DEFAULT_CREDENTIALS)

    def save(self):
        try:
            with open(self.cfg_path, "w", encoding="utf-8") as f:
                json.dump(
                    {k: v for k, v in self._cfg.items() if k != "credentials"},
                    f, ensure_ascii=False, indent=2,
                )
            enc = crypto.encrypt_dict(
                {"credentials": self._cfg["credentials"]}, self._passphrase
            )
            with open(self.cred_path, "w", encoding="utf-8") as f:
                f.write(enc)
        except Exception as e:
            log.error(f"保存配置失败: {e}")

    def get(self, key: str, default=None):
        return self._cfg.get(key, default)

    def set(self, key: str, value: Any):
        self._cfg[key] = value
        self.save()

    def get_credential(self, disk: str) -> dict:
        return dict(self._cfg.get("credentials", {}).get(disk, {}))

    def set_credential(self, disk: str, fields: dict):
        creds = self._cfg.setdefault("credentials", dict(DEFAULT_CREDENTIALS))
        creds.setdefault(disk, {})
        creds[disk].update(fields)
        self.save()

    def clear_credential(self, disk: str):
        creds = self._cfg.get("credentials", {})
        if disk in creds:
            creds[disk] = dict(DEFAULT_CREDENTIALS.get(disk, {}))
            self.save()

    def get_pref(self, key: str, default=None):
        return self._cfg.get("preferences", {}).get(key, default)

    def set_pref(self, key: str, value):
        self._cfg.setdefault("preferences", {})[key] = value
        self.save()

    def incr_stat(self, ok: bool):
        s = self._cfg.setdefault("stats", {"total": 0, "success": 0, "fail": 0})
        s["total"] = s.get("total", 0) + 1
        if ok:
            s["success"] = s.get("success", 0) + 1
        else:
            s["fail"] = s.get("fail", 0) + 1
        self.save()

    def get_stats(self) -> dict:
        return dict(self._cfg.get("stats", {}))
