# -*- coding: utf-8 -*-
"""配置页：手动配置各网盘凭据 + 偏好设置"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QLineEdit, QPushButton, QHBoxLayout,
    QGroupBox, QLabel, QFileDialog, QMessageBox, QTableWidget, QTableWidgetItem,
    QHeaderView,
)

from ..logger import get_logger

log = get_logger("ui.config")

_FIELD_MAP = {
    "aliyun": [("authorization", "Authorization Token")],
    "quark": [("cookie", "Cookie")],
    "uc": [("cookie", "Cookie")],
    "yun139": [("authorization", "Authorization"), ("cookie", "Cookie")],
    "cloud189": [("access_token", "AccessToken")],
    "pan123": [("token", "Token")],
    "guangya": [("login_json", "登录信息 JSON")],
    "feijipan": [("account", "账号"), ("password", "密码")],
}

_DISPLAY = {
    "aliyun": "阿里云盘", "quark": "夸克网盘", "uc": "UC网盘",
    "yun139": "移动云盘", "cloud189": "天翼云盘", "pan123": "123云盘",
    "guangya": "光鸭云盘", "feijipan": "小飞机网盘",
}


class ConfigTab(QWidget):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self._edits: dict[tuple, QLineEdit] = {}
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(12)

        for disk, fields in _FIELD_MAP.items():
            gb = QGroupBox(_DISPLAY.get(disk, disk))
            fl = QFormLayout(gb)
            for key, label in fields:
                le = QLineEdit()
                if key in ("login_json",):
                    le.setPlaceholderText('{"access_token":"...","refresh_token":"...",...}')
                else:
                    le.setPlaceholderText(f"手动填写 {label}")
                le.setEchoMode(QLineEdit.Password)
                cred = self.config.get_credential(disk)
                le.setText(str(cred.get(key, "") or ""))
                fl.addRow(label, le)
                self._edits[(disk, key)] = le
            save_btn = QPushButton("保存")
            save_btn.clicked.connect(lambda _=None, d=disk: self._save(disk))
            fl.addRow(save_btn)
            lay.addWidget(gb)

        pref = QGroupBox("偏好设置")
        pfl = QFormLayout(pref)
        self.dl_dir_edit = QLineEdit(self.config.get_pref("download_dir", ""))
        pfl.addRow("默认下载目录", self._dir_row(self.dl_dir_edit))
        lay.addWidget(pref)

        stat = QGroupBox("统计")
        sl = QVBoxLayout(stat)
        self.stat_label = QLabel()
        sl.addWidget(self.stat_label)
        clr = QPushButton("重置统计")
        clr.clicked.connect(self._reset_stat)
        sl.addWidget(clr)
        lay.addWidget(stat)
        self._refresh_stat()

    def _dir_row(self, edit):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(edit, 1)
        b = QPushButton("浏览")
        b.clicked.connect(lambda: self._pick_dir(edit))
        h.addWidget(b)
        return w

    def _pick_dir(self, edit: QLineEdit):
        d = QFileDialog.getExistingDirectory(self, "选择下载目录", edit.text())
        if d:
            edit.setText(d)

    def _save(self, disk: str):
        fields = {}
        for (d, key), le in self._edits.items():
            if d == disk:
                fields[key] = le.text().strip()
        self.config.set_credential(disk, fields)
        self.config.set_pref("download_dir", self.dl_dir_edit.text().strip())
        QMessageBox.information(self, "已保存", f"{_DISPLAY.get(disk)} 凭据已保存（AES 加密）")

    def _reset_stat(self):
        self.config.set("stats", {"total": 0, "success": 0, "fail": 0})
        self._refresh_stat()

    def _refresh_stat(self):
        s = self.config.get_stats()
        self.stat_label.setText(
            f"总解析次数：{s.get('total', 0)}  "
            f"成功：{s.get('success', 0)}  失败：{s.get('fail', 0)}"
        )

    def showEvent(self, e):
        super().showEvent(e)
        self._refresh_stat()
