# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['FrancoBackup.py'],
    pathex=[],
    binaries=[],
    datas=[('FrancOS_Backup.ico', '.'), ('FrancOS_Backup.png', '.'), ('previews', 'previews')],
    hiddenimports=['pystray._win32', 'en_gui', 'en_motor'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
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
    name='FrancOS_Backup_2026.11.29-s',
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
    icon=['FrancOS_Backup.ico'],
)
