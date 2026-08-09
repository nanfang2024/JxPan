# -*- coding: utf-8 -*-
"""关于页：项目信息 + 反馈渠道"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton, QHBoxLayout, QFrame,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

from .. import __version__, __app_name__, __feedback_email__, __telegram_channel__


class AboutTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(40, 30, 40, 30)
        root.setSpacing(16)

        title = QLabel(__app_name__)
        title.setFont(QFont("", 22, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        root.addWidget(title)

        ver = QLabel(f"版本 v{__version__}    基于 Cloudflare Workers JxPan 移植")
        ver.setAlignment(Qt.AlignCenter)
        ver.setStyleSheet("color:#888;")
        root.addWidget(ver)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("color:#ddd;")
        root.addWidget(line)

        desc = QLabel(
            "一体化桌面端工具，集成网盘扫码登录 / 分享直链解析 / 文件下载管理。\n"
            "支持阿里、夸克、UC、天翼、移动、123、光鸭、小飞机、蓝奏云等 10+ 平台。\n\n"
            "解析逻辑完全本地实现，无需依赖外部服务，凭据 AES-GCM 加密本地存储。"
        )
        desc.setWordWrap(True)
        desc.setAlignment(Qt.AlignLeft)
        root.addWidget(desc)

        root.addSpacing(10)
        root.addWidget(self._contact_row())
        root.addStretch()

    def _contact_row(self):
        box = QFrame()
        lay = QVBoxLayout(box)
        lay.setSpacing(8)

        fb = QLabel("意见反馈邮箱")
        fb.setStyleSheet("color:#2c7be5;font-weight:bold;")
        lay.addWidget(fb)
        fb_row = QHBoxLayout()
        self.email_btn = QPushButton(__feedback_email__)
        self.email_btn.setCursor(Qt.PointingHandCursor)
        self.email_btn.setStyleSheet(self._btn_css())
        self.email_btn.clicked.connect(lambda: _open_mailto(__feedback_email__))
        fb_row.addWidget(self.email_btn)
        fb_row.addStretch()
        lay.addLayout(fb_row)

        tg = QLabel("Telegram 频道")
        tg.setStyleSheet("color:#2c7be5;font-weight:bold;")
        lay.addWidget(tg)
        tg_row = QHBoxLayout()
        self.tg_btn = QPushButton(__telegram_channel__)
        self.tg_btn.setCursor(Qt.PointingHandCursor)
        self.tg_btn.setStyleSheet(self._btn_css())
        self.tg_btn.clicked.connect(lambda: _open_url(__telegram_channel__))
        tg_row.addWidget(self.tg_btn)
        tg_row.addStretch()
        lay.addLayout(tg_row)
        return box

    @staticmethod
    def _btn_css():
        return (
            "QPushButton{padding:6px 14px;border:1px solid #2c7be5;"
            "border-radius:4px;background:#fff;color:#2c7be5;}"
            "QPushButton:hover{background:#2c7be5;color:#fff;}"
        )


def _open_url(url: str):
    from PyQt5.QtGui import QDesktopServices
    from PyQt5.QtCore import QUrl
    QDesktopServices.openUrl(QUrl(url))


def _open_mailto(email: str):
    _open_url(f"mailto:{email}")
