"""界面配置保存错误提示。"""
from PySide6.QtWidgets import QMessageBox

from app.utils import config


def save_config_update(parent, changes: dict, section: str | None = None) -> bool:
    try:
        config.update_json(config.CONFIG_FILE, changes, section)
    except config.ConfigError as exc:
        QMessageBox.warning(parent, "配置保存失败", str(exc))
        return False
    return True
