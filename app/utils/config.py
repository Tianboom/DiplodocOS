"""路径与配置读写工具。"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any

# 项目根目录：
# - 源码运行：D:\autoproject
# - 打包成 exe 后：exe 所在目录（data/logs 生成在 exe 旁边，保证持久化）
if getattr(sys, "frozen", False):
    BASE_DIR: Path = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR: Path = BASE_DIR / "data"
LOGS_DIR: Path = BASE_DIR / "logs"
TEMPLATES_DIR: Path = DATA_DIR / "templates"

ACCOUNTS_FILE: Path = DATA_DIR / "accounts.txt"
CONFIG_FILE: Path = DATA_DIR / "config.json"
LOG_FILE: Path = LOGS_DIR / "run.log"
_CONFIG_LOCK = threading.RLock()


class ConfigError(RuntimeError):
    """配置读取或写入失败，调用方应提示用户。"""


def ensure_dirs() -> None:
    """确保运行所需的目录都存在。"""
    for directory in (DATA_DIR, LOGS_DIR, TEMPLATES_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def _read_object(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("配置根节点必须是 JSON 对象")
    return data


def _backup_path(path: Path) -> Path:
    return path.with_name(path.name + ".bak")


@contextmanager
def _file_lock(path: Path):
    """协调多个程序实例的配置更新。锁文件保留，进程退出后系统释放锁。"""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = path.with_name(path.name + ".lock").open("a+b")
    except OSError as exc:
        raise ConfigError(f"无法创建配置锁：{exc}") from exc
    with handle:
        if os.name == "nt":
            import msvcrt

            def acquire():
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            def acquire():
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

        deadline = time.monotonic() + 2
        while True:
            try:
                acquire()
                break
            except OSError as exc:
                if time.monotonic() >= deadline:
                    raise ConfigError("配置正被其他程序使用，请稍后重试。") from exc
                time.sleep(0.05)
        # 关闭文件时由操作系统释放锁。
        yield


def load_json(path: Path | str, default: Any = None) -> Any:
    """读取配置，主文件损坏时尝试备份。无法恢复时明确报错。"""
    path = Path(path)
    with _CONFIG_LOCK:
        try:
            return _read_object(path)
        except FileNotFoundError:
            if not _backup_path(path).exists():
                return default
        except (ValueError, UnicodeError):
            pass
        except OSError as exc:
            raise ConfigError(f"无法读取配置 {path}：{exc}") from exc
        try:
            return _read_object(_backup_path(path))
        except (OSError, ValueError, UnicodeError) as exc:
            raise ConfigError(f"配置 {path} 损坏或缺失，且备份不可用，请先保留文件并检查。") from exc


def _atomic_write(path: Path, content: bytes) -> None:
    """在同一目录写入临时文件，刷盘后替换目标。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def atomic_write(path: Path | str, content: bytes) -> None:
    """在目标目录原子写入字节。"""
    _atomic_write(Path(path), content)


def _preserve_corrupt(path: Path) -> None:
    if path.exists():
        archive = path.with_name(path.name + ".corrupt-" + uuid.uuid4().hex)
        _atomic_write(archive, path.read_bytes())


def recover_json(path: Path | str) -> bool:
    """启动时从备份恢复损坏或缺失的主文件，保留损坏原件。"""
    path = Path(path)
    with _CONFIG_LOCK, _file_lock(path):
        try:
            _read_object(path)
            return False
        except FileNotFoundError:
            if not _backup_path(path).exists():
                return False
        except (ValueError, UnicodeError):
            pass
        except OSError as exc:
            raise ConfigError(f"无法读取配置 {path}：{exc}") from exc
        try:
            _read_object(_backup_path(path))
            _preserve_corrupt(path)
            _atomic_write(path, _backup_path(path).read_bytes())
            return True
        except (OSError, ValueError, UnicodeError) as exc:
            raise ConfigError(f"无法恢复配置 {path}，请保留原文件并检查备份。") from exc


def save_json(path: Path | str, data: Any) -> None:
    """先保存上一版有效配置，再原子替换主文件。"""
    path = Path(path)
    with _CONFIG_LOCK, _file_lock(path):
        _save_json_locked(path, data)


def _save_json_locked(path: Path, data: Any) -> None:
    if not isinstance(data, dict):
        raise ConfigError("配置根节点必须是 JSON 对象")
    with _CONFIG_LOCK:
        try:
            content = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
            if path.exists():
                previous = path.read_bytes()
                try:
                    _read_object(path)
                except (ValueError, UnicodeError):
                    # 不覆盖唯一的损坏文件，也不覆盖有效备份。
                    _read_object(_backup_path(path))
                    _preserve_corrupt(path)
                else:
                    if previous == content:
                        return
                    _atomic_write(_backup_path(path), previous)
            _atomic_write(path, content)
        except (OSError, ValueError, TypeError, UnicodeError) as exc:
            raise ConfigError(f"无法安全保存配置 {path}：{exc}") from exc


def update_json(path: Path | str, changes: dict, section: str | None = None) -> None:
    """在进程内及进程间锁保护下读取、合并并保存指定字段。"""
    path = Path(path)
    with _CONFIG_LOCK, _file_lock(path):
        data = load_json(path, {}) or {}
        if section is None:
            data.update(changes)
        else:
            current = data.get(section)
            if not isinstance(current, dict):
                current = {}
            current.update(changes)
            data[section] = current
        _save_json_locked(path, data)
