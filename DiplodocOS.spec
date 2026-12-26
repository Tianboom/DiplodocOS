# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules
from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH)
datas = [(str(ROOT / 'app' / 'ui' / 'assets'), 'app/ui/assets')]
binaries = []
hiddenimports = ['PySide6.QtSvg', 'Qt']
hiddenimports += collect_submodules('mss')
hiddenimports += collect_submodules('pynput')
tmp_ret = collect_all('NodeGraphQt')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    [str(ROOT / 'main.py')],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
# 当前仅使用 OpenCV 图像处理，不使用视频文件编解码。
a.binaries = [item for item in a.binaries
              if not Path(item[0]).name.lower().startswith('opencv_videoio_ffmpeg')]
a.datas = [item for item in a.datas
           if not Path(item[0]).name.lower().startswith('opencv_videoio_ffmpeg')]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='DiplodocOS',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[str(ROOT / 'app' / 'ui' / 'assets' / 'dip.ico')],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='DiplodocOS',
)
