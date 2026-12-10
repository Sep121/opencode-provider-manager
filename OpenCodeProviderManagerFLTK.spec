# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_all

fltk_datas, fltk_binaries, fltk_hidden = collect_all('fltk')

a = Analysis(
    ['main_fltk.py'],
    pathex=[],
    binaries=fltk_binaries,
    datas=fltk_datas,
    hiddenimports=fltk_hidden
    + ['config_manager', 'provider_builder', 'validators', 'fltk_theme'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'gui', 'styles'],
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
    name='OpenCodeProviderManagerFLTK',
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
