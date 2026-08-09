# -*- coding: utf-8 -*-
"""主窗口：组装各标签页 + 日志桥接"""

import os
import sys

from PyQt5.QtWidgets import (
    QMainWindow, QTabWidget, QStatusBar, QApplication,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QIcon

from .. import __app_name__, __version__
from ..logger import setup_logger, log_bridge, get_logger
from ..config import Config
from ..download import DownloadManager
from .parse_tab import ParseTab
from .config_tab import ConfigTab
from .login_tab import LoginTab
from .download_tab import DownloadTab
from .about_tab import AboutTab

log = get_logger("ui.main")


class MainWindow(QMainWindow):
    def __init__(self, data_dir: str):
        super().__init__()
        self.data_dir = data_dir
        self.config = Config(data_dir)
        self.download_mgr = DownloadManager(
            self.config.get_pref("download_dir") or
            os.path.join(data_dir, "downloads")
        )

        setup_logger(os.path.join(data_dir, "logs"))
        self.setWindowTitle(f"{__app_name__} v{__version__}")
        self.resize(960, 660)
        self.setMinimumSize(820, 560)

        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.setFont(QFont("", 10))

        self.parse_tab = ParseTab(self.config, self.download_mgr)
        self.config_tab = ConfigTab(self.config)
        self.login_tab = LoginTab(self.config)
        self.download_tab = DownloadTab(self.download_mgr, self.config)
        self.about_tab = AboutTab()

        tabs.addTab(self.parse_tab, "直链解析")
        tabs.addTab(self.login_tab, "扫码登录")
        tabs.addTab(self.config_tab, "凭据配置")
        tabs.addTab(self.download_tab, "下载管理")
        tabs.addTab(self.about_tab, "关于")
        self.setCentralWidget(tabs)
        self.tabs = tabs

        sb = QStatusBar()
        self.setStatusBar(sb)
        sb.showMessage("就绪", 3000)

        log_bridge.log_message.connect(self._on_log)
        log.info(f"{__app_name__} v{__version__} 启动完成")

    def _on_log(self, level: str, msg: str):
        if level in ("WARNING", "ERROR"):
            self.statusBar().showMessage(msg[:120], 5000)

    def closeEvent(self, e):
        try:
            self.config.save()
        except Exception:
            pass
        super().closeEvent(e)
