# -*- coding: utf-8 -*-
"""日志模块：控制台 + 文件双输出，GUI 信号桥接"""

import logging
import os
import sys
from datetime import datetime

from PyQt5.QtCore import QObject, pyqtSignal


class _SignalBridge(QObject):
    log_message = pyqtSignal(str, str)


log_bridge = _SignalBridge()


class _GuiHandler(logging.Handler):
    def emit(self, record):
        try:
            level = record.levelname
            msg = self.format(record)
            log_bridge.log_message.emit(level, msg)
        except Exception:
            pass


def setup_logger(log_dir: str | None = None) -> logging.Logger:
    logger = logging.getLogger("jxpan")
    if logger.handlers:
        return logger
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    sh = logging.StreamHandler(sys.stdout)
    sh.setLevel(logging.INFO)
    sh.setFormatter(fmt)
    logger.addHandler(sh)

    if log_dir:
        try:
            os.makedirs(log_dir, exist_ok=True)
            fh = logging.FileHandler(
                os.path.join(log_dir, f"jxpan_{datetime.now():%Y%m%d}.log"),
                encoding="utf-8",
            )
            fh.setLevel(logging.DEBUG)
            fh.setFormatter(fmt)
            logger.addHandler(fh)
        except Exception:
            pass

    gh = _GuiHandler()
    gh.setLevel(logging.INFO)
    gh.setFormatter(fmt)
    logger.addHandler(gh)

    return logger


def get_logger(name: str = "jxpan") -> logging.Logger:
    return logging.getLogger(name)
