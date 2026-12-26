"""课程表面板（单选执行模式）。

- 列：星期一～星期五 + 星期六A + 星期六B + 可增减的临时列。
- 行：每天 9 节（上午5节 + 下午4节，末节 16:53）。
- 顶部「执行课表」单选：每次打开程序手动选一个，只执行该列。
- 每个格子右键：编辑（科目 / 时间）、清空、立即执行本格。
"""
from __future__ import annotations

import re
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtCore import QTime

from app.models.timetable import (
    PERIOD_COUNT,
    PERIOD_TIMES,
    WEEKDAY_NAMES,
    TimetableCell,
    TimetableColumn,
    TriggerDef,
    default_columns,
    is_valid_time,
    parse_timetable_text,
)
from app.ui.partbutton import PartButton
from app.utils import config
from app.ui.config_save import save_config_update
from app.utils.textfile import read_text_auto


class CellEditDialog(QDialog):
    """编辑单个课程格：科目 / 时间 / 特殊启用。"""

    def __init__(self, cell: TimetableCell, known_subjects, parent=None):
        super().__init__(parent)
        self.setWindowTitle("编辑课程格")

        self.subject_combo = QComboBox()
        self.subject_combo.setEditable(True)
        self.subject_combo.addItems(known_subjects)
        if cell.subject:
            index = self.subject_combo.findText(cell.subject)
            if index >= 0:
                self.subject_combo.setCurrentIndex(index)
            else:
                self.subject_combo.setEditText(cell.subject)

        self.time_edit = QTimeEdit()
        self.time_edit.setDisplayFormat("HH:mm")
        qtime = QTime.fromString(cell.time, "HH:mm")
        if qtime.isValid():
            self.time_edit.setTime(qtime)

        self.enabled_chk = QCheckBox("启用本格（到点触发登录）")
        self.enabled_chk.setChecked(bool(cell.enabled))

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QFormLayout(self)
        layout.addRow("科目", self.subject_combo)
        layout.addRow("时间", self.time_edit)
        layout.addRow("启用", self.enabled_chk)
        layout.addRow(buttons)

    def result_subject(self) -> str:
        return self.subject_combo.currentText().strip()

    def result_time(self) -> str:
        return self.time_edit.time().toString("HH:mm")

    def result_enabled(self) -> bool:
        return self.enabled_chk.isChecked()


class PeriodTimeDialog(QDialog):
    """设置某一节课的默认时间（课程表左侧「节次 / 时间」列）。"""

    def __init__(self, period_number: int, time_text: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"设置第{period_number}节时间")

        self.time_edit = QTimeEdit()
        self.time_edit.setDisplayFormat("HH:mm")
        qtime = QTime.fromString(time_text, "HH:mm")
        if qtime.isValid():
            self.time_edit.setTime(qtime)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QFormLayout(self)
        layout.addRow("时间", self.time_edit)
        layout.addRow(buttons)

    def result_time(self) -> str:
        return self.time_edit.time().toString("HH:mm")


class _PurpleSelectionDelegate(QStyledItemDelegate):
    """选中格子时叠加半透明紫色（盖住格子自身底色）。"""

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        if option.state & QStyle.State_Selected:
            painter.fillRect(option.rect, QColor(113, 80, 184, 40))


class TimetablePanel(QWidget):
    start_requested = Signal()
    stop_requested = Signal()
    run_now_requested = Signal(str)

    ROW_HEADER = 0
    ROW_PERIOD_START = 1

    def __init__(self, log_panel=None, parent=None):
        super().__init__(parent)
        self.log_panel = log_panel
        self.columns: list[TimetableColumn] = []
        self.period_times: list[str] = list(PERIOD_TIMES)
        self.known_subjects: list[str] = []
        self.selected_column_id = None
        self._ui_scale = 1.0
        self._build_ui()
        self._load()
        self._rebuild()

    # ---------- UI ----------
    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("执行课表"))
        self.combo_profile = QComboBox()
        self.combo_profile.setMinimumWidth(150)
        self.combo_profile.currentIndexChanged.connect(self._on_profile_changed)
        row1.addWidget(self.combo_profile)

        self.btn_add_temp = PartButton("＋ 临时列")
        self.btn_add_temp.clicked.connect(self.add_temp_column)
        row1.addWidget(self.btn_add_temp)

        self.btn_import = PartButton("导入课程表 txt")
        self.btn_import.clicked.connect(self.import_timetable)
        row1.addWidget(self.btn_import)
        row1.addStretch(1)

        self.lbl_status = QLabel("调度：未运行")
        self.btn_start = PartButton("开始调度")
        self.btn_start.clicked.connect(lambda: self.start_requested.emit())
        self.btn_stop = PartButton("停止调度")
        self.btn_stop.clicked.connect(lambda: self.stop_requested.emit())
        row1.addWidget(self.lbl_status)
        row1.addWidget(self.btn_start)
        row1.addWidget(self.btn_stop)
        layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.lbl_hint = QLabel(
            "每次手动选择执行课表。右键格子可编辑、清空或立即执行，右键节次可设置时间，右键临时列表头可改名或删除。连续同科目仅首次触发。"
        )
        self.lbl_hint.setObjectName("sectionCaption")
        self.lbl_hint.setWordWrap(True)
        row2.addWidget(self.lbl_hint, 1)
        layout.addLayout(row2)

        self.table = QTableWidget(self)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_context_menu)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setWordWrap(True)
        layout.addWidget(self.table)

        self.set_running(False)

    # ---------- 对外 ----------
    def set_ui_scale(self, scale):
        self._ui_scale = scale
        self.table.setColumnWidth(0, round(92 * scale))
        for c, column in enumerate(self.columns, start=1):
            self.table.setColumnWidth(c, round((108 if column.is_temp else 92) * scale))
        for row in range(self.table.rowCount()):
            self.table.setRowHeight(row, round((40 if row == self.ROW_HEADER else 42) * scale))

    def refresh_subjects(self, subjects: list[str]) -> None:
        self.known_subjects = [subject for subject in subjects if subject]

    def set_running(self, running: bool) -> None:
        self.btn_start.setEnabled(not running)
        self.btn_stop.setEnabled(running)
        self.lbl_status.setText("调度：运行中" if running else "调度：未运行")

    def trigger_defs(self) -> list[TriggerDef]:
        """只输出「当前选中的执行课表」里的触发。

        连续两节科目相同时（上一节与下一节相同），后一节不再触发登录。
        科目为空或「特殊启用」关闭的格子会把连续判断打断。
        """
        if not self.selected_column_id:
            return []
        column = self._find_column(self.selected_column_id)
        if column is None:
            return []
        defs: list[TriggerDef] = []
        previous_subject = ""
        for period, cell in enumerate(column.cells):
            subject = cell.subject if (cell.subject and cell.enabled) else ""
            if subject and subject == previous_subject:
                previous_subject = subject
                continue
            if subject:
                defs.append(
                    TriggerDef(
                        key=f"{column.id}:{period}",
                        weekday=-1,  # 单选模式：不按真实星期，手动选中的课表每天都执行
                        time=cell.time,
                        subject=subject,
                        label=f"{column.name} 第{period + 1}节",
                    )
                )
            previous_subject = subject
        return defs

    # ---------- 数据 ----------
    def _load(self) -> None:
        data = config.load_json(config.CONFIG_FILE, {}) or {}
        raw = data.get("timetable")
        if isinstance(raw, dict):
            self.period_times = self._normalize_period_times(raw.get("period_times"))
            columns_raw = raw.get("columns")
        else:
            self.period_times = list(PERIOD_TIMES)
            columns_raw = None
        if columns_raw:
            self.columns = [
                TimetableColumn.from_dict(item, self.period_times)
                for item in columns_raw
            ]
        else:
            self.columns = default_columns()
        self._migrate_names()

    def _normalize_period_times(self, values) -> list[str]:
        """规范化每节课默认时间：缺省/非法项回退到内置默认时间。"""
        result = list(PERIOD_TIMES)
        if isinstance(values, list):
            for index, value in enumerate(values[:PERIOD_COUNT]):
                if isinstance(value, str) and is_valid_time(value):
                    result[index] = value
        return result

    def _migrate_names(self) -> None:
        rename = {
            "星期六": "星期六A",
            "周六": "星期六A",
            "星期天": "星期六B",
            "星期日": "星期六B",
            "周日": "星期六B",
            "周天": "星期六B",
        }
        for column in self.columns:
            if not column.is_temp:
                column.name = rename.get(column.name, column.name)

    def _save(self) -> None:
        timetable = {
            "columns": [column.to_dict() for column in self.columns],
            "period_times": list(self.period_times),
        }
        save_config_update(self, {"timetable": timetable})

    def _log(self, message: str) -> None:
        if self.log_panel is not None:
            self.log_panel.log(message)

    def _find_column(self, col_id: str) -> TimetableColumn | None:
        for column in self.columns:
            if column.id == col_id:
                return column
        return None

    def _column_index(self, col_id: str) -> int:
        for index, column in enumerate(self.columns):
            if column.id == col_id:
                return index
        return -1

    # ---------- 单选执行课表 ----------
    def _refresh_profile_combo(self) -> None:
        current = self.selected_column_id
        self.combo_profile.blockSignals(True)
        self.combo_profile.clear()
        self.combo_profile.addItem("（未选择）", None)
        for column in self.columns:
            self.combo_profile.addItem(column.name, column.id)
        if current:
            index = self.combo_profile.findData(current)
            if index >= 0:
                self.combo_profile.setCurrentIndex(index)
            else:
                self.selected_column_id = None
                self.combo_profile.setCurrentIndex(0)
        else:
            self.combo_profile.setCurrentIndex(0)
        self.combo_profile.blockSignals(False)

    def _on_profile_changed(self, _index: int) -> None:
        self.selected_column_id = self.combo_profile.currentData()
        if self.selected_column_id:
            column = self._find_column(self.selected_column_id)
            self._log(
                f"已选择执行课表：{column.name if column else self.selected_column_id}"
            )
        else:
            self._log("未选择执行课表，定时不会触发")

    # ---------- 构建表格 ----------
    def _header_text(self, column: TimetableColumn) -> str:
        return column.name

    def _rebuild(self) -> None:
        self.table.setRowCount(0)
        self.table.setColumnCount(0)

        ncols = 1 + len(self.columns)
        self.table.setRowCount(self.ROW_PERIOD_START + PERIOD_COUNT)
        self.table.setColumnCount(ncols)

        self.table.setColumnWidth(0, round(92 * self._ui_scale))
        for c, column in enumerate(self.columns, start=1):
            self.table.setColumnWidth(c, round((92 if not column.is_temp else 108) * self._ui_scale))
        self.table.setRowHeight(self.ROW_HEADER, round(40 * self._ui_scale))

        # 表头
        header_head = QTableWidgetItem("节次 / 时间")
        header_head.setBackground(QColor("#eae7f1"))
        header_head.setForeground(QColor("#514b60"))
        header_head.setTextAlignment(Qt.AlignCenter)
        header_head.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
        self.table.setItem(self.ROW_HEADER, 0, header_head)
        for c, column in enumerate(self.columns, start=1):
            item = QTableWidgetItem(self._header_text(column))
            item.setBackground(QColor("#eae7f1"))
            item.setForeground(QColor("#514b60"))
            item.setTextAlignment(Qt.AlignCenter)
            item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(self.ROW_HEADER, c, item)

        # 各节
        for period in range(PERIOD_COUNT):
            row = self.ROW_PERIOD_START + period
            self.table.setRowHeight(row, round(42 * self._ui_scale))
            label = QTableWidgetItem(f"第{period + 1}节\n{self.period_times[period]}")
            label.setBackground(QColor("#f0edf6"))
            label.setForeground(QColor("#5b526c"))
            label.setTextAlignment(Qt.AlignCenter)
            label.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(row, 0, label)
            for c, column in enumerate(self.columns, start=1):
                cell = column.cells[period]
                item = QTableWidgetItem()
                item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                self._update_cell_item(item, cell, self.period_times[period])
                self.table.setItem(row, c, item)

        self._refresh_profile_combo()

    def _update_cell_item(
        self, item: QTableWidgetItem, cell: TimetableCell, default_time: str
    ) -> None:
        if cell.subject:
            text = cell.subject
            if cell.time != default_time:
                text = f"{cell.subject}\n{cell.time}"
            item.setToolTip(cell.subject if cell.enabled else f"{cell.subject}（未启用）")
        else:
            text = ""
            item.setToolTip("")
        item.setText(text)
        item.setTextAlignment(Qt.AlignCenter)

        if not cell.subject:
            item.setBackground(QColor("#ffffff"))
            item.setForeground(QColor("#777183"))
        elif not cell.enabled:
            item.setBackground(QColor("#eeedf2"))
            item.setForeground(QColor("#777183"))
        else:
            item.setBackground(QColor("#e8dff8"))
            item.setForeground(QColor("#50358b"))

    def _update_cell(self, column_index: int, period: int) -> None:
        if not (0 <= column_index < len(self.columns)):
            return
        column = self.columns[column_index]
        item = self.table.item(self.ROW_PERIOD_START + period, column_index + 1)
        if item is not None:
            self._update_cell_item(item, column.cells[period], self.period_times[period])

    def _update_header_text(self, column_index: int) -> None:
        if not (0 <= column_index < len(self.columns)):
            return
        item = self.table.item(self.ROW_HEADER, column_index + 1)
        if item is not None:
            item.setText(self._header_text(self.columns[column_index]))

    # ---------- 右键 ----------
    def _on_context_menu(self, pos) -> None:
        index = self.table.indexAt(pos)
        if not index.isValid():
            return
        row, col = index.row(), index.column()

        # 临时列表头：改名 / 删除
        if row == self.ROW_HEADER and col >= 1:
            column_index = col - 1
            if not (0 <= column_index < len(self.columns)):
                return
            column = self.columns[column_index]
            if not column.is_temp:
                return
            menu = QMenu(self)
            act_rename = menu.addAction("修改名称")
            act_delete = menu.addAction("删除此临时列")
            chosen = menu.exec(self.table.viewport().mapToGlobal(pos))
            if chosen is act_rename:
                self._rename_column(column.id)
            elif chosen is act_delete:
                self.delete_temp_column(column.id)
            return

        # 左侧「节次 / 时间」列：设置该节默认时间
        if col == 0 and row >= self.ROW_PERIOD_START:
            period = row - self.ROW_PERIOD_START
            if 0 <= period < PERIOD_COUNT:
                menu = QMenu(self)
                act_time = menu.addAction(f"设置第{period + 1}节时间…")
                chosen = menu.exec(self.table.viewport().mapToGlobal(pos))
                if chosen is act_time:
                    self._edit_period_time(period)
            return

        # 课程格：编辑 / 清空 / 立即执行
        if row < self.ROW_PERIOD_START or col < 1:
            return
        column_index = col - 1
        period = row - self.ROW_PERIOD_START
        if not (0 <= column_index < len(self.columns) and 0 <= period < PERIOD_COUNT):
            return
        cell = self.columns[column_index].cells[period]
        menu = QMenu(self)
        act_edit = menu.addAction("编辑本格（科目/时间）")
        act_clear = menu.addAction("清空本格")
        menu.addSeparator()
        act_run = menu.addAction("立即执行本格科目")
        chosen = menu.exec(self.table.viewport().mapToGlobal(pos))
        if chosen is act_edit:
            self._edit_cell(column_index, period)
        elif chosen is act_clear:
            self._clear_cell(column_index, period)
        elif chosen is act_run:
            if cell.subject:
                self.run_now_requested.emit(cell.subject)
            else:
                QMessageBox.information(self, "提示", "该格没有填写科目。")

    def _edit_cell(self, column_index: int, period: int) -> None:
        cell = self.columns[column_index].cells[period]
        dialog = CellEditDialog(cell, self.known_subjects, self)
        if dialog.exec() == QDialog.Accepted:
            cell.subject = dialog.result_subject()
            cell.time = dialog.result_time()
            cell.enabled = dialog.result_enabled()
            self._update_cell(column_index, period)
            self._save()

    def _update_left_time(self, period: int) -> None:
        row = self.ROW_PERIOD_START + period
        item = self.table.item(row, 0)
        if item is not None:
            item.setText(f"第{period + 1}节\n{self.period_times[period]}")

    def _edit_period_time(self, period: int) -> None:
        old = self.period_times[period]
        dialog = PeriodTimeDialog(period + 1, old, self)
        if dialog.exec() != QDialog.Accepted:
            return
        new = dialog.result_time()
        if new == old:
            return
        self.period_times[period] = new
        # 只同步仍在用旧默认时间的格子；手工改过时间的格子保持原样
        for column in self.columns:
            cell = column.cells[period]
            if cell.time == old:
                cell.time = new
        self._update_left_time(period)
        for column_index in range(len(self.columns)):
            self._update_cell(column_index, period)
        self._save()
        self._log(f"第{period + 1}节默认时间已改为 {new}")

    def _clear_cell(self, column_index: int, period: int) -> None:
        column = self.columns[column_index]
        if not column.cells[period].subject:
            return
        answer = QMessageBox.question(self, "确认", "清空这一格？")
        if answer != QMessageBox.Yes:
            return
        column.cells[period] = TimetableCell(
            subject="", time=self.period_times[period], enabled=True
        )
        self._update_cell(column_index, period)
        self._save()

    # ---------- 导入课程表 ----------
    @staticmethod
    def _read_text_file(path: str) -> str:
        """按 UTF-8（含 BOM）→ GBK → GB18030 顺序解码课程表文件。"""
        return read_text_auto(path)

    def _fixed_columns(self) -> list[TimetableColumn]:
        """星期一～星期六B 这 7 个固定列（临时列不参与导入）。"""
        return [column for column in self.columns if not column.is_temp][: len(WEEKDAY_NAMES)]

    def import_timetable(self) -> None:
        """按《格式要求》导入课程表 txt：重置 7 个固定列，临时列保留。"""
        path, _ = QFileDialog.getOpenFileName(
            self,
            "导入课程表",
            str(config.DATA_DIR),
            "文本文件 (*.txt);;所有文件 (*)",
        )
        if not path:
            return
        try:
            text = self._read_text_file(path)
        except OSError as exc:
            QMessageBox.warning(self, "导入失败", f"无法读取文件：\n{exc}")
            return

        entries, errors = parse_timetable_text(text)
        fixed = self._fixed_columns()
        if not fixed:
            QMessageBox.warning(self, "导入失败", "找不到星期一～星期六B 的固定列。")
            return

        # 先重置 7 个固定列的 9 个格子（临时列保留原样）
        for column in fixed:
            column.cells = [
                TimetableCell(subject="", time=self.period_times[p], enabled=True)
                for p in range(PERIOD_COUNT)
            ]

        by_weekday = {column.weekday: column for column in fixed}
        applied = 0
        for entry in entries:
            column = by_weekday.get(entry.weekday)
            if column is None:
                continue
            cell = column.cells[entry.period]
            cell.subject = entry.subject
            cell.time = entry.time or self.period_times[entry.period]
            cell.enabled = entry.enabled
            applied += 1

        self._rebuild()
        self._save()
        self._log(
            f"已导入课程表：{applied} 个课程格（{Path(path).name}，错误 {len(errors)} 条）"
        )
        if errors:
            preview = "\n".join(errors[:15])
            more = f"\n…另有 {len(errors) - 15} 条" if len(errors) > 15 else ""
            QMessageBox.warning(
                self,
                "导入完成（有提示）",
                f"已导入 {applied} 个课程格，但有 {len(errors)} 条格式提示：\n\n"
                f"{preview}{more}",
            )
        else:
            QMessageBox.information(self, "导入完成", f"已导入 {applied} 个课程格。")

    # ---------- 临时列 ----------
    def _rename_column(self, col_id: str) -> None:
        column = self._find_column(col_id)
        if column is None:
            return
        text, ok = QInputDialog.getText(self, "修改名称", "临时列名称：", text=column.name)
        if ok and text.strip():
            column.name = text.strip()
            self._update_header_text(self._column_index(col_id))
            self._refresh_profile_combo()
            self._save()

    def add_temp_column(self) -> None:
        existing = {column.name for column in self.columns}
        number = 1
        while f"临时{number}" in existing:
            number += 1
        self.columns.append(
            TimetableColumn(
                id=f"temp_{uuid4().hex[:8]}",
                name=f"临时{number}",
                weekday=-1,
                enabled=True,
                is_temp=True,
                cells=[
                    TimetableCell(subject="", time=self.period_times[p], enabled=True)
                    for p in range(PERIOD_COUNT)
                ],
            )
        )
        self._rebuild()
        self._save()
        self._log(f"已添加临时列：临时{number}")

    def delete_temp_column(self, col_id: str) -> None:
        column = self._find_column(col_id)
        if column is None or not column.is_temp:
            return
        answer = QMessageBox.question(self, "确认", f"删除临时列「{column.name}」？")
        if answer != QMessageBox.Yes:
            return
        self.columns = [item for item in self.columns if item.id != col_id]
        if self.selected_column_id == col_id:
            self.selected_column_id = None
        self._rebuild()
        self._save()
        self._log(f"已删除临时列：{column.name}")

