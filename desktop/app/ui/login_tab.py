# -*- coding: utf-8 -*-
"""扫码登录页：选择网盘 -> 显示二维码 -> 轮询 -> 保存凭据"""

import base64
from io import BytesIO

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QLineEdit, QMessageBox, QStackedWidget, QApplication,
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt5.QtGui import QPixmap

from ..login import get_loginer, list_loginers
from ..login.guangya import GuangyaLogin
from ..login.adapter import cred_to_storage
from ..logger import get_logger

log = get_logger("ui.login")


class _PollThread(QThread):
    polled = pyqtSignal(object)

    def __init__(self, loginer, interval=2000, parent=None):
        super().__init__(parent)
        self.loginer = loginer
        self.interval = interval
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        while not self._stop:
            try:
                state = self.loginer.poll()
            except Exception as e:
                log.exception(f"轮询异常: {e}")
                from ..login.base import LoginState
                state = LoginState(status="error", message=str(e))
            self.polled.emit(state)
            if state.status in ("confirmed", "expired", "error"):
                return
            self.msleep(self.interval)


class LoginTab(QWidget):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self.loginer = None
        self._poll_thread = None
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)

        row = QHBoxLayout()
        row.addWidget(QLabel("网盘："))
        self.combo = QComboBox()
        for dt, name, mode in list_loginers():
            self.combo.addItem(f"{name}（{mode}）", dt)
        row.addWidget(self.combo, 1)
        self.start_btn = QPushButton("开始登录")
        self.start_btn.clicked.connect(self._start)
        row.addWidget(self.start_btn)
        lay.addLayout(row)

        self.hint = QLabel("选择网盘后点击「开始登录」")
        self.hint.setAlignment(Qt.AlignCenter)
        self.hint.setStyleSheet("color:#666;")
        lay.addWidget(self.hint)

        self.stack = QStackedWidget()
        self.stack.setMinimumHeight(320)
        self.qr_label = QLabel("等待二维码...")
        self.qr_label.setAlignment(Qt.AlignCenter)
        self.qr_label.setStyleSheet("background:#f5f5f5;border:1px solid #eee;")
        self.stack.addWidget(self.qr_label)

        self.sms_box = QWidget()
        sl = QVBoxLayout(self.sms_box)
        sl.setContentsMargins(40, 40, 40, 40)
        sl.addWidget(QLabel("光鸭验证码登录"))
        self.phone_edit = QLineEdit()
        self.phone_edit.setPlaceholderText("手机号，如 +86 13800138000")
        sl.addWidget(self.phone_edit)
        send_row = QHBoxLayout()
        self.send_btn = QPushButton("发送验证码")
        self.send_btn.clicked.connect(self._send_sms)
        send_row.addWidget(self.send_btn)
        send_row.addStretch()
        sl.addLayout(send_row)
        self.code_edit = QLineEdit()
        self.code_edit.setPlaceholderText("输入收到的验证码")
        sl.addWidget(self.code_edit)
        self.verify_btn = QPushButton("验证并登录")
        self.verify_btn.clicked.connect(self._verify_sms)
        sl.addWidget(self.verify_btn)
        self.stack.addWidget(self.sms_box)
        lay.addWidget(self.stack, 1)

        self.status = QLabel("就绪")
        self.status.setStyleSheet("color:#666;")
        lay.addWidget(self.status)

    def _start(self):
        dt = self.combo.currentData()
        self.loginer = get_loginer(dt)
        if not self.loginer:
            QMessageBox.warning(self, "提示", "暂不支持该网盘登录")
            return
        if dt == "guangya":
            self.stack.setCurrentIndex(1)
            self.hint.setText("可使用扫码或下方验证码登录")
        else:
            self._begin_qr(dt)

    def _begin_qr(self, dt):
        try:
            info = self.loginer.begin()
        except Exception as e:
            QMessageBox.critical(self, "失败", str(e))
            return
        b64 = info.get("qr_base64")
        self.hint.setText(info.get("hint", "请扫码"))
        if b64:
            pix = QPixmap()
            pix.loadFromData(base64.b64decode(b64.encode("ascii")), "PNG")
            self.qr_label.setPixmap(pix.scaled(300, 300, Qt.KeepAspectRatio,
                                               Qt.SmoothTransformation))
            self.stack.setCurrentIndex(0)
        self._start_poll()

    def _start_poll(self):
        if self._poll_thread:
            self._poll_thread.stop()
            self._poll_thread.wait(1000)
        self._poll_thread = _PollThread(self.loginer)
        self._poll_thread.polled.connect(self._on_polled)
        self._poll_thread.start()
        self.status.setText("等待扫码确认...")

    def _on_polled(self, state):
        if state.status == "waiting":
            return
        if state.status == "confirmed" and state.credential:
            storage = cred_to_storage(self.combo.currentData(), state.credential)
            self.config.set_credential(self.combo.currentData(), storage)
            self.status.setText("登录成功，凭据已保存")
            QMessageBox.information(self, "成功", "登录成功，凭据已加密保存")
            self._cleanup()
        elif state.status == "expired":
            self.status.setText("二维码已过期，请重新开始")
            self._cleanup()
        elif state.status == "error":
            self.status.setText(f"登录错误：{state.message}")
            self._cleanup()

    def _send_sms(self):
        if not isinstance(self.loginer, GuangyaLogin):
            QMessageBox.warning(self, "提示", "验证码登录仅光鸭可用")
            return
        phone = self.phone_edit.text().strip()
        if not phone:
            QMessageBox.warning(self, "提示", "请输入手机号")
            return
        try:
            info = self.loginer.begin(mode="sms", phone=phone)
            self.hint.setText(info.get("hint", ""))
        except Exception as e:
            QMessageBox.critical(self, "失败", str(e))

    def _verify_sms(self):
        code = self.code_edit.text().strip()
        if not code:
            QMessageBox.warning(self, "提示", "请输入验证码")
            return
        state = self.loginer.verify_sms(code)
        if state.status == "confirmed" and state.credential:
            storage = cred_to_storage("guangya", state.credential)
            self.config.set_credential("guangya", storage)
            self.status.setText("登录成功，凭据已保存")
            QMessageBox.information(self, "成功", "登录成功，凭据已加密保存")
            self._cleanup()
        else:
            QMessageBox.warning(self, "失败", state.message or "验证失败")

    def _cleanup(self):
        if self._poll_thread:
            self._poll_thread.stop()
            self._poll_thread.wait(1500)
            self._poll_thread = None
