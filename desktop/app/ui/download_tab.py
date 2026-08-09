# -*- coding: utf-8 -*-
"""下载页：任务列表 + 进度"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QProgressBar, QFileDialog, QMessageBox,
)
from PyQt5.QtCore import Qt

from ..logger import get_logger

log = get_logger("ui.download")


class DownloadTab(QWidget):
    def __init__(self, download_mgr, config, parent=None):
        super().__init__(parent)
        self.mgr = download_mgr
        self.config = config
        self._rows: dict[str, int] = {}
        self._build()
        self.mgr.progress.connect(self._on_progress)
        self.mgr.finished.connect(self._on_finished)

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("下载任务列表"))
        bar.addStretch()
        self.open_btn = QPushButton("打开下载目录")
        self.open_btn.clicked.connect(self._open_dir)
        bar.addWidget(self.open_btn)
        lay.addLayout(bar)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["文件名", "大小", "进度", "速度", "状态"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table, 1)

    def _ensure_row(self, url: str) -> int:
        if url in self._rows:
            return self._rows[url]
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(""))
        self.table.setItem(row, 1, QTableWidgetItem(""))
        bar = QProgressBar()
        bar.setRange(0, 100)
        self.table.setCellWidget(row, 2, bar)
        self.table.setItem(row, 3, QTableWidgetItem(""))
        self.table.setItem(row, 4, QTableWidgetItem("排队中"))
        self._rows[url] = row
        return row

    def _on_progress(self, url: str, done: int, total: int, speed: float):
        row = self._ensure_row(url)
        if total > 0:
            pct = int(done * 100 / total)
        else:
            pct = 0
        bar = self.table.cellWidget(row, 2)
        if bar:
            bar.setValue(pct)
        self.table.item(row, 1).setText(self._human(total))
        self.table.item(row, 3).setText(f"{speed / 1024 / 1024:.2f} MB/s"
                                        if speed else "")
        self.table.item(row, 4).setText("下载中")

    def _on_finished(self, url: str, ok: bool, msg: str):
        row = self._rows.get(url)
        if row is None:
            return
        self.table.item(row, 4).setText("完成" if ok else f"失败：{msg[:20]}")
        if ok:
            self.table.item(row, 0).setText(self._base_name(msg))

    def _open_dir(self):
        d = self.config.get_pref("download_dir") or self.mgr.default_dir
        from PyQt5.QtGui import QDesktopServices
        from PyQt5.QtCore import QUrl
        QDesktopServices.openUrl(QUrl.fromLocalFile(d))

    @staticmethod
    def _base_name(p: str) -> str:
        try:
            from os.path import basename
            return basename(p)
        except Exception:
            return p

    @staticmethod
    def _human(n: int) -> str:
        try:
            n = float(n)
        except (TypeError, ValueError):
            return ""
        for u in ("B", "KB", "MB", "GB", "TB"):
            if n < 1024:
                return f"{n:.2f} {u}"
            n /= 1024
        return f"{n:.2f} PB"
