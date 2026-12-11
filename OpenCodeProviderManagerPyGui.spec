# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_all

dpg_datas, dpg_binaries, dpg_hidden = collect_all('dearpygui')

a = Analysis(
    ['main_pygui.py'],
    pathex=[],
    binaries=dpg_binaries,
    datas=dpg_datas,
    hiddenimports=dpg_hidden
    + ['config_manager', 'provider_builder', 'validators', 'pygui_theme'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'gui', 'styles', 'fltk', 'fltk_gui', 'fltk_theme',
              'PySide6', 'qt_gui', 'qt_theme'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='OpenCodeProviderManagerPyGui',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
