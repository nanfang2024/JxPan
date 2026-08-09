# -*- coding: utf-8 -*-
"""下载管理：流式下载 + 进度信号"""

import os
import time
from dataclasses import dataclass, field

import requests
from PyQt5.QtCore import QObject, QThread, pyqtSignal

from .logger import get_logger

log = get_logger("download")

_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")


@dataclass
class DownloadTask:
    url: str
    file_name: str
    save_dir: str
    total: int = 0
    downloaded: int = 0
    status: str = "pending"  # pending/running/paused/done/error
    error: str = ""
    start_ts: float = 0.0
    path: str = ""
    speed: float = 0.0


class DownloadWorker(QObject):
    progress = pyqtSignal(str, int, int, float)
    finished = pyqtSignal(str, bool, str)

    def __init__(self, task: DownloadTask):
        super().__init__()
        self.task = task
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        t = self.task
        t.status = "running"
        t.start_ts = time.time()
        try:
            os.makedirs(t.save_dir, exist_ok=True)
            fname = t.file_name or os.path.basename(t.url) or "download.bin"
            safe = fname.split("?")[0].split("/")[-1] or "download.bin"
            t.path = os.path.join(t.save_dir, safe)
            with requests.get(t.url, stream=True, timeout=60,
                              headers={"User-Agent": _UA}) as r:
                r.raise_for_status()
                t.total = int(r.headers.get("Content-Length", 0))
                last_ts = time.time()
                last_bytes = 0
                with open(t.path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1 << 20):
                        if self._stop:
                            t.status = "paused"
                            self.progress.emit(t.url, t.downloaded, t.total, 0)
                            self.finished.emit(t.url, False, "已暂停")
                            return
                        if chunk:
                            f.write(chunk)
                            t.downloaded += len(chunk)
                            now = time.time()
                            if now - last_ts >= 0.5:
                                speed = (t.downloaded - last_bytes) / (now - last_ts)
                                t.speed = speed
                                self.progress.emit(t.url, t.downloaded, t.total, speed)
                                last_ts = now
                                last_bytes = t.downloaded
                t.status = "done"
                self.progress.emit(t.url, t.downloaded, t.total, 0)
                self.finished.emit(t.url, True, t.path)
        except Exception as e:
            t.status = "error"
            t.error = str(e)
            log.exception(f"下载失败 [{t.file_name}]: {e}")
            self.finished.emit(t.url, False, str(e))


class DownloadManager(QObject):
    progress = pyqtSignal(str, int, int, float)
    finished = pyqtSignal(str, bool, str)

    def __init__(self, default_dir: str):
        super().__init__()
        self.default_dir = default_dir
        self.tasks: dict[str, DownloadTask] = {}
        self._workers: dict[str, DownloadWorker] = {}
        self._threads: dict[str, QThread] = {}

    def start(self, url: str, file_name: str, save_dir: str | None = None) -> str:
        key = url
        if key in self.tasks and self.tasks[key].status == "running":
            return key
        task = DownloadTask(
            url=url, file_name=file_name,
            save_dir=save_dir or self.default_dir,
        )
        self.tasks[key] = task
        th = QThread()
        w = DownloadWorker(task)
        w.moveToThread(th)
        th.started.connect(w.run)
        w.progress.connect(self.progress)
        w.finished.connect(self._on_finished)
        w.finished.connect(th.quit)
        self._threads[key] = th
        self._workers[key] = w
        th.start()
        return key

    def stop(self, url: str):
        w = self._workers.get(url)
        if w:
            w.stop()

    def _on_finished(self, url: str, ok: bool, msg: str):
        self.finished.emit(url, ok, msg)
        th = self._threads.pop(url, None)
        if th:
            th.wait(1000)
            th.deleteLater()
        self._workers.pop(url, None)

    def all_tasks(self) -> list[DownloadTask]:
        return list(self.tasks.values())
