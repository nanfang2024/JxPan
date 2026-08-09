# -*- coding: utf-8 -*-
"""AES-GCM 加密：保护本地存储的敏感凭据"""

import base64
import hashlib
import os
import json

from Crypto.Cipher import AES


_SALT = b"jxpan-desktop-salt-v1"
_KEY_LEN = 32
_NONCE_LEN = 12


def derive_key(passphrase: str) -> bytes:
    if not passphrase:
        passphrase = "jxpan-default-key"
    return hashlib.pbkdf2_hmac(
        "sha256", passphrase.encode("utf-8"), _SALT, 200000, dklen=_KEY_LEN
    )


def encrypt_dict(data: dict, passphrase: str) -> str:
    raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
    key = derive_key(passphrase)
    cipher = AES.new(key, AES.MODE_GCM, nonce=os.urandom(_NONCE_LEN))
    ct, tag = cipher.encrypt_and_digest(raw)
    blob = cipher.nonce + tag + ct
    return base64.b64encode(blob).decode("ascii")


def decrypt_dict(token: str, passphrase: str) -> dict:
    if not token:
        return {}
    blob = base64.b64decode(token.encode("ascii"))
    if len(blob) < _NONCE_LEN + 16:
        raise ValueError("密文长度异常")
    nonce = blob[:_NONCE_LEN]
    tag = blob[_NONCE_LEN:_NONCE_LEN + 16]
    ct = blob[_NONCE_LEN + 16:]
    key = derive_key(passphrase)
    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
    raw = cipher.decrypt_and_verify(ct, tag)
    return json.loads(raw.decode("utf-8"))


def encrypt_str(text: str, passphrase: str) -> str:
    return encrypt_dict({"v": text}, passphrase)


def decrypt_str(token: str, passphrase: str) -> str:
    data = decrypt_dict(token, passphrase)
    return data.get("v", "")
