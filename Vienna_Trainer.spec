# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[
        ("assets/mh-logo.png", "assets"),
        ("assets/mh-icon.png", "assets"),
        ("assets/previews/*.png", "assets/previews"),
        ("assets/audio/multi_capacity", "assets/audio/multi_capacity"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
# pygame and pygame._sdl2 must share the same SDL runtime.
# The pygame hook also places SDL2.dll inside pygame/.
if any(entry[0].replace("\\", "/") == "pygame/SDL2.dll" for entry in a.binaries):
    a.binaries = [entry for entry in a.binaries if entry[0] != "SDL2.dll"]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Vienna_Trainer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    icon="assets/mh-icon.ico",
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
