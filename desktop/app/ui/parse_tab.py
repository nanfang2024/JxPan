# -*- coding: utf-8 -*-
"""解析页：输入分享链接 -> 解析 -> 展示结果 -> 下载/复制"""

import json
import re

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QComboBox, QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox,
    QCheckBox, QApplication,
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal

from ..parsers import auto_detect
from ..parsers.registry import list_parsers
from ..logger import get_logger

log = get_logger("ui.parse")


class _ParseWorker(QThread):
    done = pyqtSignal(object)

    def __init__(self, url: str, creds: dict):
        super().__init__()
        self.url = url
        self.creds = creds

    def run(self):
        try:
            r = auto_detect(self.url, self.creds)
            self.done.emit(r)
        except Exception as e:
            from ..parsers.base import ParseResult
            log.exception(f"解析线程异常: {e}")
            self.done.emit(ParseResult(ok=False, message=str(e)))


class ParseTab(QWidget):
    def __init__(self, config, download_mgr, parent=None):
        super().__init__(parent)
        self.config = config
        self.download_mgr = download_mgr
        self._worker = None
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)

        row = QHBoxLayout()
        row.addWidget(QLabel("分享链接："))
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("粘贴网盘分享链接，如 https://www.alipan.com/s/xxxxx")
        self.url_input.returnPressed.connect(self.do_parse)
        row.addWidget(self.url_input, 1)
        self.parse_btn = QPushButton("解析")
        self.parse_btn.clicked.connect(self.do_parse)
        row.addWidget(self.parse_btn)
        lay.addLayout(row)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("解析器："))
        self.parser_combo = QComboBox()
        self.parser_combo.addItem("自动识别", "")
        for dt, name in list_parsers():
            self.parser_combo.addItem(name, dt)
        row2.addWidget(self.parser_combo)
        self.redir_check = QCheckBox("解析后自动下载")
        row2.addWidget(self.redir_check)
        row2.addStretch()
        lay.addLayout(row2)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["文件名", "大小", "直链", "操作"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table, 1)

        self.status = QLabel("就绪")
        self.status.setStyleSheet("color:#666;")
        lay.addWidget(self.status)

    def do_parse(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "提示", "请输入分享链接")
            return
        self.parse_btn.setEnabled(False)
        self.status.setText("解析中...")
        creds = self.config.get("credentials", {})
        self._worker = _ParseWorker(url, creds)
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _on_done(self, result):
        self.parse_btn.setEnabled(True)
        self.config.incr_stat(result.ok)
        self.table.setRowCount(0)
        if not result.ok:
            self.status.setText(f"解析失败：{result.message}")
            QMessageBox.warning(self, "解析失败", result.message or "未知错误")
            return

        items = result.files or [{
            "name": result.file_name, "size": result.file_size,
            "url": result.direct_url,
        }]
        for it in items:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(it.get("name", "")))
            self.table.setItem(row, 1, QTableWidgetItem(it.get("size", "")))
            durl = it.get("url") or result.direct_url
            self.table.setItem(row, 2, QTableWidgetItem(durl))
            op = QWidget()
            opl = QHBoxLayout(op)
            opl.setContentsMargins(2, 2, 2, 2)
            cp = QPushButton("复制")
            cp.clicked.connect(lambda _=None, u=durl: QApplication.clipboard().setText(u))
            dl = QPushButton("下载")
            dl.clicked.connect(lambda _=None, u=durl, n=it.get("name", ""):
                               self._download(u, n))
            opl.addWidget(cp)
            opl.addWidget(dl)
            self.table.setCellWidget(row, 3, op)

        self.status.setText(
            f"解析成功：{result.file_name or result.files[0]['name'] if result.files else ''} | "
            f"{result.file_size or ''}"
        )
        log.info(f"解析成功 [{result.disk_type}]: {result.file_name}")

        if self.redir_check.isChecked() and result.direct_url:
            self._download(result.direct_url, result.file_name)

    def _download(self, url: str, name: str):
        if not url:
            QMessageBox.warning(self, "提示", "直链为空")
            return
        save_dir = self.config.get_pref("download_dir") or ""
        self.download_mgr.start(url, name, save_dir or None)
        self.status.setText(f"已添加下载：{name}")

    def append_log(self, level: str, msg: str):
        if level in ("WARNING", "ERROR"):
            self.status.setText(msg[:80])
