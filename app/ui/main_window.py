"""主窗口：账号 / 课程表 / 调试页。"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QMainWindow,
    QMenu,
    QSplitter,
    QSystemTrayIcon,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.automation import Automation
from app.core.graph_runner import GraphRunner
from app.core.scheduler import SchedulerWorker
from app.core.vision import Vision
from app.models.account import Account
from app.ui.account_panel import AccountPanel
from app.ui.frameless import FramelessResizeMixin
from app.ui.flow_graph_panel import FlowGraphPanel
from app.ui.log_panel import LogPanel
from app.ui.shell_widgets import PageHeading, SideNavigation
from app.ui.settings_panel import SettingsPanel
from app.ui.timetable_panel import TimetablePanel
from app.ui.titlebar import TitleBar
from app.ui.transitions import PageTransitions
from app.ui.ui_scale import UiScaleController
from app.ui.visuals import make_icon
from app.utils import config
from app.utils.beijing_time import beijing_now_str
from app.utils.mouse_activity import MouseActivityMonitor


class MainWindow(FramelessResizeMixin, QMainWindow):
    log_message = Signal(str)

    def __init__(self):
        super().__init__()
        self._lock_aspect_ratio = True
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setWindowTitle("DiplodocOS")
        self.setWindowIcon(self._make_icon())
        self.resize(1180, 800)
        self.setMinimumSize(944, 640)
        self._scheduler: SchedulerWorker | None = None
        self._login_runner = None
        self._login_queue: list[dict] = []
        self._quitting = False
        self._tray_hint_shown = False
        self.tray = None
        self._transitions = PageTransitions(self)
        self._last_page_index = 0
        config.ensure_dirs()
        self._build_ui()
        self._scale_controller = UiScaleController(self)
        self._start_clock()
        self._refresh_schedule_subjects()
        self.log_panel.log("程序启动，当前北京时间：" + beijing_now_str())
        self._start_scheduler()
        self._init_frameless_resize()

    def set_ui_scale(self, scale):
        self.navigation.set_ui_scale(scale)
        self.title_bar.set_ui_scale(scale)
        self.timetable_panel.set_ui_scale(scale)
        self.account_panel.table.verticalHeader().setDefaultSectionSize(round(30 * scale))

    # ---------- UI ----------
    def _build_ui(self) -> None:
        central = QWidget(self)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # 无边框窗口的自定义标题栏
        self.title_bar = TitleBar(self)
        self.title_bar.minimize_clicked.connect(self.showMinimized)
        self.title_bar.maximize_clicked.connect(self._toggle_maximize)
        self.title_bar.close_clicked.connect(self.close)
        outer.addWidget(self.title_bar)

        # 左侧导航与右侧工作区
        content = QWidget(self)
        content.setObjectName("appContent")
        body_layout = QHBoxLayout(content)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)
        self.navigation = SideNavigation(content)
        body_layout.addWidget(self.navigation)
        page_host = QWidget(content)
        page_host.setObjectName("pageHost")
        content_layout = QVBoxLayout(page_host)
        content_layout.setContentsMargins(22, 18, 22, 14)
        content_layout.setSpacing(14)
        self.page_heading = PageHeading(page_host)
        content_layout.addWidget(self.page_heading)

        splitter = QSplitter(Qt.Vertical, content)
        self.tabs = QTabWidget(splitter)
        self.tabs.tabBar().hide()

        self.log_panel = LogPanel()
        self.log_message.connect(self.log_panel.log)

        self.vision = Vision(templates_dir=config.TEMPLATES_DIR, log=self._log)
        self.mouse_monitor = MouseActivityMonitor()
        if not self.mouse_monitor.start():
            self.log_panel.log(
                "警告：鼠标使用检测启动失败（pynput 不可用或被占用），将不做鼠标占用判断"
            )
        self.automation = Automation(
            log=self._log, vision=self.vision, mouse_monitor=self.mouse_monitor
        )
        self.settings_panel = SettingsPanel()
        self.automation.mouse_idle_seconds = self.settings_panel.mouse_idle_seconds.value()
        self.settings_panel.mouse_idle_seconds_changed.connect(self._set_mouse_idle_seconds)

        self.account_panel = AccountPanel(log_panel=self.log_panel)
        self.account_panel.accounts_changed.connect(self._on_accounts_changed)

        self.timetable_panel = TimetablePanel(log_panel=self.log_panel)
        self.timetable_panel.start_requested.connect(self._start_scheduler)
        self.timetable_panel.stop_requested.connect(self._stop_scheduler)
        self.timetable_panel.run_now_requested.connect(self._on_run_now)

        self.flow_panel = FlowGraphPanel(
            log_panel=self.log_panel, automation=self.automation
        )

        self.tabs.addTab(self.account_panel, "账号管理")
        self.tabs.addTab(self.timetable_panel, "课程表")
        self.tabs.addTab(self.flow_panel, "流程编辑")
        self.tabs.addTab(self.settings_panel, "设置")
        self.tabs.tabBar().hide()
        self.navigation.page_requested.connect(self.tabs.setCurrentIndex)
        self.tabs.currentChanged.connect(self._on_page_changed)

        splitter.addWidget(self.tabs)
        splitter.addWidget(self.log_panel)
        splitter.setSizes([580, 180])

        content_layout.addWidget(splitter)
        body_layout.addWidget(page_host, 1)
        outer.addWidget(content)
        self.setCentralWidget(central)
        self.statusBar().showMessage("就绪")
        self.statusBar().setSizeGripEnabled(True)

        background_menu = QMenu(self.title_bar)
        hide_action = background_menu.addAction("隐藏到后台")
        hide_action.triggered.connect(self._hide_to_tray)
        quit_action = background_menu.addAction("退出")
        quit_action.triggered.connect(self._quit_app)
        self.title_bar.set_background_menu(background_menu)

        self._setup_tray()

    def _on_page_changed(self, index: int) -> None:
        if index < 0:
            return
        self.navigation.set_current(index)
        self.page_heading.set_current(index)
        direction = 1 if index >= self._last_page_index else -1
        self._last_page_index = index
        page = self.tabs.widget(index)
        # 节点画布保留原生绘制，避免叠加透明效果影响交互。
        self._transitions.play(page, direction, fade=page is not self.flow_panel)

    def _log(self, message: str) -> None:
        # 线程安全：工作线程通过信号转到主线程写日志
        self.log_message.emit(message)

    def _set_mouse_idle_seconds(self, seconds: int) -> None:
        self.automation.mouse_idle_seconds = seconds

    def _start_clock(self) -> None:
        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_status)
        self._clock_timer.start(1000)

    def _update_status(self) -> None:
        count = len(self.account_panel.get_accounts())
        queue = len(self._login_queue)
        self.statusBar().showMessage(
            f"北京时间：{beijing_now_str()}    账号数：{count}    待登录：{queue}"
        )

    # ---------- 账号联动 ----------
    def _refresh_schedule_subjects(self) -> None:
        subjects: list[str] = []
        for account in self.account_panel.get_accounts():
            if account.subject and account.subject not in subjects:
                subjects.append(account.subject)
        self.timetable_panel.refresh_subjects(subjects)

    def _on_accounts_changed(self) -> None:
        self._update_status()
        self._refresh_schedule_subjects()

    # ---------- 定时调度 ----------
    def _start_scheduler(self) -> None:
        if self._scheduler is not None and self._scheduler.isRunning():
            return
        self._scheduler = SchedulerWorker(self.timetable_panel.trigger_defs, self)
        self._scheduler.triggered.connect(self._on_schedule_triggered)
        self._scheduler.start()
        self.timetable_panel.set_running(True)
        self.log_panel.log("定时调度已启动")

    def _stop_scheduler(self) -> None:
        worker = self._scheduler
        if worker is None:
            return
        self._scheduler = None
        worker.stop()
        worker.wait(3000)
        worker.deleteLater()
        self.timetable_panel.set_running(False)
        self.log_panel.log("定时调度已停止")

    def _on_schedule_triggered(self, trigger) -> None:
        self.log_panel.log(
            f"【定时触发】{trigger.label}  {trigger.time}  科目：{trigger.subject}"
        )
        self._enqueue_login(trigger.subject, reason="定时")

    # ---------- 手动立即执行 ----------
    def _on_run_now(self, subject: str) -> None:
        self._enqueue_login(subject, reason="手动")

    # ---------- 登录任务（统一走节点流程） ----------
    def _find_account_by_subject(self, subject: str) -> Account | None:
        matches = [
            account
            for account in self.account_panel.get_accounts()
            if account.subject == subject
        ]
        if not matches:
            return None
        if len(matches) > 1:
            self.log_panel.log(
                f"警告：科目「{subject}」对应 {len(matches)} 个账号，使用第一个：{matches[0].number}"
            )
        return matches[0]

    def _enqueue_login(self, subject: str, reason: str = "定时") -> None:
        account = self._find_account_by_subject(subject)
        if account is None:
            self.log_panel.log(f"【{reason}】未找到科目「{subject}」对应的账号，已跳过")
            return
        self._login_queue.append(
            {"subject": subject, "number": account.number, "reason": reason}
        )
        self.log_panel.log(
            f"【{reason}】加入登录队列：科目「{subject}」 号码「{account.number}」"
        )
        self._update_status()
        self._start_next_login()

    def _start_next_login(self) -> None:
        if self._login_runner is not None:
            return
        if self.flow_panel.is_busy():
            QTimer.singleShot(300, self._start_next_login)
            return
        if not self._login_queue:
            return
        if not self.flow_panel.has_flow():
            self.log_panel.log("没有可用的节点流程（缺少步骤节点），本次登录已跳过")
            self._login_queue.clear()
            return
        task = self._login_queue.pop(0)
        context = {"number": task["number"], "subject": task["subject"]}
        runner = GraphRunner(self.flow_panel.snapshot(), self.automation, context=context)
        self._login_runner = runner
        runner.progress.connect(self._on_login_progress)
        runner.finished_ok.connect(self._on_login_finished_ok)
        runner.failed.connect(self._on_login_failed)
        runner.finished.connect(self._on_login_thread_finished)
        self.log_panel.log(
            f"【{task['reason']}】开始登录（节点流程）：科目「{task['subject']}」 号码「{task['number']}」"
        )
        runner.start()

    def _on_login_progress(self, message: str) -> None:
        self.log_panel.log("  " + message)

    def _on_login_finished_ok(self) -> None:
        self.log_panel.log("登录流程完成")

    def _on_login_failed(self, message: str) -> None:
        self.log_panel.log(f"登录流程失败：{message}")

    def _on_login_thread_finished(self) -> None:
        runner = self._login_runner
        self._login_runner = None
        if runner is not None:
            runner.deleteLater()
        self._update_status()
        QTimer.singleShot(0, self._start_next_login)

    def _stop_login_runner(self) -> None:
        runner = self._login_runner
        self._login_runner = None
        self._login_queue.clear()
        if runner is not None and runner.isRunning():
            runner.stop()
            runner.wait(3000)

    # ---------- 后台托盘 ----------
    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = None
            return
        self.tray = QSystemTrayIcon(self._make_icon(), self)
        self.tray.setToolTip("定时自动登录软件")
        menu = QMenu()
        show_action = menu.addAction("显示主界面")
        hide_action = menu.addAction("隐藏到后台")
        menu.addSeparator()
        quit_action = menu.addAction("退出")
        show_action.triggered.connect(self._show_window)
        hide_action.triggered.connect(self._hide_to_tray)
        quit_action.triggered.connect(self._quit_app)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()
        # 隐藏窗口后程序仍继续运行（定时/登录不受影响）
        QApplication.instance().setQuitOnLastWindowClosed(False)

    def _make_icon(self) -> QIcon:
        icon_path = Path(__file__).resolve().parent / "assets" / "dip.ico"
        if icon_path.exists():
            return QIcon(str(icon_path))
        return make_icon("brand", size=48)

    def _toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def _hide_to_tray(self) -> None:
        if self.tray is None:
            self.showMinimized()
            return
        self.hide()

    def _show_window(self) -> None:
        self.setWindowState(Qt.WindowNoState)
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            if self.isVisible():
                self._hide_to_tray()
            else:
                self._show_window()

    def _cleanup(self) -> None:
        self.account_panel.flush_save()
        self._stop_scheduler()
        self._stop_login_runner()
        self.flow_panel.shutdown()
        self.mouse_monitor.stop()

    def _quit_app(self) -> None:
        self._quitting = True
        self._cleanup()
        if self.tray is not None:
            self.tray.hide()
        QApplication.instance().quit()

    def closeEvent(self, event) -> None:
        if self._quitting or self.tray is None:
            self._cleanup()
            event.accept()
            return
        event.ignore()
        self._hide_to_tray()
        if not self._tray_hint_shown:
            self._tray_hint_shown = True
            self.tray.showMessage(
                "定时自动登录软件",
                "已隐藏到后台运行。右键托盘图标可退出。",
                QSystemTrayIcon.Information,
                3000,
            )
