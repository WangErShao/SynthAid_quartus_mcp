# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('src/synthaid_quartus_mcp/tools', 'synthaid_quartus_mcp/tools'), ('src/synthaid_quartus_mcp/analysis', 'synthaid_quartus_mcp/analysis'), ('src/synthaid_quartus_mcp/quartus', 'synthaid_quartus_mcp/quartus')]
binaries = []
hiddenimports = ['synthaid_quartus_mcp.tools.diagnostic_tools', 'synthaid_quartus_mcp.tools.flow_tools', 'synthaid_quartus_mcp.tools.introspect_tools', 'synthaid_quartus_mcp.tools.report_tools', 'synthaid_quartus_mcp.tools.session_tools', 'synthaid_quartus_mcp.tools.tcl_tools']
tmp_ret = collect_all('starlette')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('uvicorn')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('pydantic')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('anyio')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['src\\synthaid_quartus_mcp\\__main__.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=['hooks'],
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
    name='synthaid-quartus-mcp',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
