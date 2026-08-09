# -*- coding: utf-8 -*-
"""自检脚本：验证模块导入、注册、加解密、URL 匹配"""

import os
import sys
import json

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt5.QtWidgets import QApplication
app = QApplication([])

errors = []

def check(name, fn):
    try:
        fn()
        print(f"[OK] {name}")
    except Exception as e:
        errors.append((name, str(e)))
        print(f"[FAIL] {name}: {e}")


def t_import_parsers():
    from app.parsers import (
        BaseParser, ParseResult, auto_detect, list_parsers, get_parser,
    )
    disks = list_parsers()
    assert len(disks) >= 9, f"解析器数量不足: {len(disks)} -> {disks}"
    print(f"     注册解析器: {len(disks)} 个 -> {[d for d,_ in disks]}")


def t_import_loginers():
    from app.login import get_loginer, list_loginers
    ls = list_loginers()
    assert len(ls) >= 5, f"登录器不足: {ls}"
    for dt, _, _ in ls:
        obj = get_loginer(dt)
        assert obj is not None, f"无法实例化 {dt}"
    print(f"     可用登录器: {len(ls)} -> {[d for d,_,_ in ls]}")


def t_import_ui():
    from app.ui import MainWindow
    from app.ui.parse_tab import ParseTab
    from app.ui.config_tab import ConfigTab
    from app.ui.login_tab import LoginTab
    from app.ui.download_tab import DownloadTab
    from app.ui.about_tab import AboutTab
    print("     UI 模块全部导入成功")


def t_crypto_roundtrip():
    from app import crypto
    data = {"authorization": "Bearer abc-123", "cookie": "k=v; k2=v2"}
    enc = crypto.encrypt_dict(data, "test-pass")
    dec = crypto.decrypt_dict(enc, "test-pass")
    assert dec == data, f"加解密不一致: {dec} != {data}"
    s = crypto.encrypt_str("hello", "p")
    assert crypto.decrypt_str(s, "p") == "hello"
    print("     AES-GCM 往返一致")


def t_config_roundtrip(tmpdir):
    from app.config import Config, DEFAULT_CREDENTIALS
    cfg = Config(tmpdir)
    cfg.set_credential("quark", {"cookie": "abc=123"})
    cfg2 = Config(tmpdir)
    assert cfg2.get_credential("quark")["cookie"] == "abc=123", \
        "凭据持久化失败"
    cfg2.incr_stat(True)
    cfg2.incr_stat(False)
    assert cfg2.get_stats()["total"] == 2
    print("     配置持久化 + 统计正常")


def t_url_match():
    from app.parsers import auto_detect
    cases = [
        ("https://www.alipan.com/s/abcd1234", "aliyun"),
        ("https://pan.quark.cn/s/abcdef", "quark"),
        ("https://drive.uc.cn/s/abcdef", "uc"),
        ("https://cloud.189.cn/t/abc123def", "cloud189"),
        ("https://www.123pan.com/s/abcd", "pan123"),
        ("https://www.feijipan.com/s/abc123defghij", "feijipan"),
        ("https://www.ilanzou.com/s/abc12345", "ilanzou"),
        ("https://wwm.lanzouq.com/abcd1234", "lanzou"),
        ("https://www.guangyapan.com/s/abcd1234", "guangya"),
    ]
    for url, expect in cases:
        from app.parsers.registry import _REGISTRY
        matched = None
        for dt, cls in _REGISTRY.items():
            if cls(credential={}).match(url):
                matched = dt
                break
        assert matched == expect, f"URL {url} 命中 {matched} 期望 {expect}"
    print(f"     URL 模式匹配: {len(cases)} 个用例全部正确")


def t_auto_detect_empty():
    from app.parsers import auto_detect
    r = auto_detect("")
    assert not r.ok and "为空" in r.message
    r2 = auto_detect("https://example.com/unknown")
    assert not r2.ok
    print("     空链接/未知链接返回失败正确")


def t_login_guangya_sms_session():
    from app.login.guangya import GuangyaLogin
    g = GuangyaLogin()
    assert hasattr(g, "verify_sms")
    assert hasattr(g, "_begin_sms")
    print("     光鸭验证码登录接口完整")


if __name__ == "__main__":
    import tempfile
    tmp = tempfile.mkdtemp()
    check("解析器导入与注册", t_import_parsers)
    check("登录器导入与实例化", t_import_loginers)
    check("UI 模块导入", t_import_ui)
    check("AES 加解密往返", t_crypto_roundtrip)
    check("配置持久化与统计", lambda: t_config_roundtrip(tmp))
    check("URL 模式匹配", t_url_match)
    check("空/未知链接处理", t_auto_detect_empty)
    check("光鸭验证码登录接口", t_login_guangya_sms_session)

    print("\n" + "=" * 50)
    if errors:
        print(f"自检失败：{len(errors)} 项")
        for n, e in errors:
            print(f"  - {n}: {e}")
        sys.exit(1)
    print("全部自检通过")
    sys.exit(0)
