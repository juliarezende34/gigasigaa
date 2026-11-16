# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all
from PyInstaller.utils.hooks import copy_metadata

datas = [('C:/Users/Julia Rezende/Documents/GitHub/gigasigaa/app.py', '.'), ('conselho.py', '.'), ('analise.py', '.'), ('evolucao.py', '.'), ('individual.py', '.'), ('turma.py', '.'), ('upload.py', '.'), ('upload_fotos.py', '.'), ('assets', 'assets'), ('.streamlit', '.streamlit'), ('utils/componentes_frontend', 'utils/componentes_frontend')]
binaries = []
hiddenimports = ['streamlit', 'utils.analise_componentes', 'utils.analise_dados', 'utils.componentes', 'utils.processando_notas']
datas += copy_metadata('streamlit')
tmp_ret = collect_all('streamlit')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['C:/Users/JULIAR~1/AppData/Local/Temp/tmpqfig5lgm.py'],
    pathex=['.', '.'],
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
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='GIGA SIGAA',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='GIGA SIGAA',
)
