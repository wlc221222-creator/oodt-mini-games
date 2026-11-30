# -*- coding: utf-8 -*-
"""Shared user profile with atomic writes, a last-good backup and migration.

Failures are returned to the controller for a visible, retryable warning.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
import tempfile

def default_save_path() -> str:
    app_data = os.environ.get("LOCALAPPDATA") or os.path.join(
        os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(app_data, "OODTMiniGames", "PlantsVsZombies", "savegame.json")


SAVE_PATH = default_save_path()
last_error = ''
last_notice = ''


def _read(path):
    with open(path, encoding='utf-8-sig') as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError('存档内容无效')
    return data


def _atomic_write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         delete=False, suffix='.tmp') as fh:
            temporary = fh.name
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)


def load() -> dict:
    global last_error, last_notice
    last_error = last_notice = ''
    target = Path(SAVE_PATH)
    try:
        return _read(target)
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as exc:
        last_error = f'存档读取失败：{exc}'
    try:
        data = _read(str(target) + '.bak')
        last_notice = '已从备份恢复进度，请点击“重试保存”修复主存档'
        return data
    except (OSError, ValueError):
        pass
    if target == Path(default_save_path()) and not target.exists():
        candidates = [Path(__file__).resolve().parent / 'savegame.json']
        if getattr(sys, 'frozen', False):
            candidates.insert(0, Path(sys.executable).parent / 'savegame.json')
        for legacy in candidates:
            if legacy == target or not legacy.is_file():
                continue
            try:
                data = _read(legacy)
            except (OSError, ValueError):
                continue
            if save(data):
                last_notice = '已迁移旧存档，源码版与 EXE 版共享进度'
            return data
    return {}


def save(data: dict) -> bool:
    global last_error, last_notice
    target = Path(SAVE_PATH)
    try:
        try:
            previous = _read(target)
        except (OSError, ValueError):
            try:
                previous = _read(str(target) + '.bak')
            except (OSError, ValueError):
                previous = data
        _atomic_write(str(target) + '.bak', previous)
        _atomic_write(target, data)
    except (OSError, ValueError, TypeError) as exc:
        last_error = f'保存失败：{exc}'
        return False
    last_error = last_notice = ''
    return True
