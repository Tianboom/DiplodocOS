"""账号管理面板。"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.models.account import Account, parse_accounts_text
from app.ui.partbutton import PartButton
from app.utils import config
from app.ui.config_save import save_config_update
from app.utils.textfile import read_text_auto


class AccountPanel(QWidget):
    """账号表格：导入、添加、删除、清空、直接编辑单元格。"""

    accounts_changed = Signal()

    def __init__(self, log_panel=None, parent=None):
        super().__init__(parent)
        self.log_panel = log_panel
        self.accounts: list[Account] = []
        self._build_ui()
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._save_now)
        self._load()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        btn_row = QHBoxLayout()
        self.btn_import = PartButton("导入 txt 账号文件")
        self.btn_import.clicked.connect(self.import_accounts)
        self.btn_add = PartButton("添加一行")
        self.btn_add.clicked.connect(self.add_account)
        self.btn_remove = PartButton("删除选中")
        self.btn_remove.clicked.connect(self.remove_selected)
        self.btn_clear = PartButton("清空")
        self.btn_clear.clicked.connect(self.clear_all)
        for btn in (self.btn_import, self.btn_add, self.btn_remove, self.btn_clear):
            btn_row.addWidget(btn)
        btn_row.addStretch(1)
        layout.addLayout(btn_row)

        self.table = QTableWidget(0, 2, self)
        self.table.setHorizontalHeaderLabels(["号码", "科目"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemChanged.connect(self._on_item_changed)
        layout.addWidget(self.table)

    # ---- 对外接口 ----
    def get_accounts(self) -> list[Account]:
        return list(self.accounts)

    # ---- 内部工具 ----
    def _log(self, message: str) -> None:
        if self.log_panel is not None:
            self.log_panel.log(message)

    # ---- 自动保存 ----
    def _load(self) -> None:
        data = config.load_json(config.CONFIG_FILE, {}) or {}
        raw = data.get("accounts", [])
        self.accounts = [Account.from_dict(entry) for entry in raw]
        self._refresh_table()

    def _save(self) -> None:
        self._save_timer.start(400)

    def _save_now(self) -> None:
        save_config_update(self, {"accounts": [account.to_dict() for account in self.accounts]})

    def flush_save(self) -> None:
        if self._save_timer.isActive():
            self._save_timer.stop()
            self._save_now()

    def _refresh_table(self) -> None:
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.accounts))
        for row, account in enumerate(self.accounts):
            self.table.setItem(row, 0, QTableWidgetItem(account.number))
            self.table.setItem(row, 1, QTableWidgetItem(account.subject))
        self.table.blockSignals(False)
        self.accounts_changed.emit()

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        row, col = item.row(), item.column()
        if 0 <= row < len(self.accounts):
            if col == 0:
                self.accounts[row].number = item.text()
            elif col == 1:
                self.accounts[row].subject = item.text()
        self.accounts_changed.emit()
        self._save()

    # ---- 操作 ----
    def import_accounts(self) -> None:
        """从 txt 导入账号：追加到现有列表，自动跳过完全重复的条目。"""
        path, _ = QFileDialog.getOpenFileName(
            self,
            "导入账号",
            str(config.DATA_DIR),
            "文本文件 (*.txt);;所有文件 (*)",
        )
        if not path:
            return
        try:
            text = read_text_auto(path)
        except OSError as exc:
            QMessageBox.warning(self, "导入失败", f"无法读取文件：\n{exc}")
            return

        parsed = parse_accounts_text(text)
        if not parsed:
            QMessageBox.warning(
                self,
                "导入失败",
                "文件中没有找到有效账号。\n格式：每行「号码 科目」，多个账号可用 Tab 分隔。",
            )
            return

        existing = {(account.number, account.subject) for account in self.accounts}
        added = 0
        duplicates = 0
        for account in parsed:
            key = (account.number, account.subject)
            if key in existing:
                duplicates += 1
                continue
            existing.add(key)
            self.accounts.append(account)
            added += 1

        if added:
            self._refresh_table()
            self._save_now()
        self._log(
            f"从 {Path(path).name} 导入账号：新增 {added} 个，跳过重复 {duplicates} 个"
        )
        QMessageBox.information(
            self,
            "导入完成",
            f"新增 {added} 个账号，跳过重复 {duplicates} 个。\n文件：{Path(path).name}",
        )

    def add_account(self) -> None:
        self.accounts.append(Account(number="", subject=""))
        self._refresh_table()
        self._log("添加了一行空白账号")
        self._save_now()

    def remove_selected(self) -> None:
        model = self.table.selectionModel()
        if model is None:
            return
        rows = sorted(
            {index.row() for index in model.selectedRows()}, reverse=True
        )
        if not rows:
            return
        for row in rows:
            if 0 <= row < len(self.accounts):
                del self.accounts[row]
        self._refresh_table()
        self._log(f"删除了 {len(rows)} 个账号")
        self._save_now()

    def clear_all(self) -> None:
        if not self.accounts:
            return
        answer = QMessageBox.question(self, "确认", "确定清空所有账号？")
        if answer == QMessageBox.Yes:
            self.accounts.clear()
            self._refresh_table()
            self._log("已清空所有账号")
            self._save_now()
