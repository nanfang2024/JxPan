# -*- coding: utf-8 -*-
"""JxPan Desktop 启动入口"""

import os
import sys


def _resolve_data_dir() -> str:
    if getattr(sys, "frozen", False):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, "JxPanDesktop")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def main():
    data_dir = _resolve_data_dir()
    os.makedirs(data_dir, exist_ok=True)

    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtGui import QIcon
    from app.ui import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("JxPanDesktop")
    app.setOrganizationName("NGZ")
    icon_path = _resolve_icon()
    if icon_path and os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    win = MainWindow(data_dir)
    win.show()
    sys.exit(app.exec_())


def _resolve_icon() -> str:
    base = os.path.dirname(os.path.abspath(__file__))
    for cand in (os.path.join(base, "assets", "icon.ico"),
                os.path.join(base, "assets", "icon.png")):
        if os.path.exists(cand):
            return cand
    return ""


if __name__ == "__main__":
    main()
