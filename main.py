"""程序入口。

运行：在 D:\\autoproject 下执行 `python main.py`（本机为 D:\\python.exe）。

注意 import 顺序：
`pyautogui`（及其依赖 pyscreeze / mouseinfo）在被 import 时就会调用
`SetProcessDPIAware()` 抢占 DPI 感知。若它们在 QApplication 之前被导入，
Qt6 之后设置 Per-Monitor V2 时会失败并打印
`SetProcessDpiAwarenessContext() failed`。因此：
先创建 QApplication，再导入 app 业务模块。

崩溃日志：启用 faulthandler，原生崩溃（段错误 / abort）与未捕获异常
都会追加写入 `logs\\crash.log`，便于排查。
"""
from __future__ import annotations

import faulthandler
import sys
import time

from PySide6.QtWidgets import QApplication


def main() -> int:
    from app.utils import config

    config.ensure_dirs()

    # 崩溃日志（保持文件对象存活，供 faulthandler 写入）
    try:
        crash_file = open(config.LOGS_DIR / "crash.log", "a", encoding="utf-8")
        faulthandler.enable(file=crash_file, all_threads=True)
    except Exception:
        crash_file = None

    def _excepthook(exc_type, exc, tb):
        import traceback

        text = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            with open(config.LOGS_DIR / "crash.log", "a", encoding="utf-8") as handle:
                handle.write(
                    f"\n[UNCAUGHT {time.strftime('%Y-%m-%d %H:%M:%S')}]\n{text}\n"
                )
        except Exception:
            pass
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = _excepthook

    # 先让 Qt 设置好 DPI 感知（Per-Monitor V2）
    app = QApplication(sys.argv)
    from PySide6.QtWidgets import QMessageBox

    try:
        recovered = config.recover_json(config.CONFIG_FILE)
    except config.ConfigError as exc:
        QMessageBox.critical(None, "配置读取失败", str(exc))
        return 1
    if recovered:
        QMessageBox.warning(None, "配置已恢复", "已从备份恢复配置。若主文件损坏，原件已另存到 data 目录。")
    app.setApplicationName("DiplodocOS")
    app.setStyle("Fusion")  # 统一不同 Windows 主题下的外观
    from app.ui.visuals import brand_icon
    app.setWindowIcon(brand_icon())

    # 注册素材字体 + 应用全局主题；theme.py 只是字符串/字体注册，QApplication 之后导入安全
    from app.ui.theme import STYLESHEET, register_fonts

    register_fonts()
    app.setStyleSheet(STYLESHEET)

    # 之后再导入业务模块（pyautogui 的 SetProcessDPIAware 会静默失败，不影响 Qt）
    from app.ui.main_window import MainWindow
    from app.ui.welcome import WelcomeWindow

    window = MainWindow()
    welcome = WelcomeWindow()
    welcome.resize(window.size())

    def enter_main() -> None:
        welcome.close()
        window.show()

    welcome.entered.connect(enter_main)
    welcome.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
