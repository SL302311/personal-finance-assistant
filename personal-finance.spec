# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置（六期）

生成 release/personal-finance/ 目录（含 personal-finance.exe 与依赖）。
前端生产产物 frontend/dist 作为数据文件随包分发。
后端 app 包与 fastapi/uvicorn/sqlalchemy 等依赖由 PyInstaller 静态分析内联打包。
"""
from pathlib import Path

ROOT = Path(SPECPATH)

a = Analysis(
    [str(ROOT / "desktop" / "launcher.py")],
    pathex=[str(ROOT / "backend")],
    binaries=[],
    datas=[
        (str(ROOT / "frontend" / "dist"), "frontend/dist"),
        (str(ROOT / "desktop" / "app_icon.ico"), "desktop"),
    ],
    hiddenimports=[
        "app", "app.main", "app.crud", "app.models", "app.schemas", "app.database",
        "uvicorn", "uvicorn.logging", "uvicorn.loops", "uvicorn.loops.auto",
        "uvicorn.protocols", "uvicorn.protocols.http", "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets", "uvicorn.protocols.websockets.auto",
        "uvicorn.server", "uvicorn.workers", "uvicorn.lifespan", "uvicorn.lifespan.on",
        "fastapi", "fastapi.encoders", "fastapi.exceptions", "fastapi.routing",
        "fastapi.dependencies", "fastapi.param_functions", "fastapi.applications",
        "sqlalchemy", "sqlalchemy.orm", "sqlalchemy.ext", "sqlalchemy.ext.declarative",
        "sqlalchemy.pool", "sqlalchemy.engine",
        "pydantic", "pydantic_core", "starlette", "starlette.applications",
        "starlette.routing", "starlette.responses", "starlette.staticfiles",
        "anyio", "h11", "httptools", "watchfiles", "click", "webview",
        "webview.platforms", "webview.platforms.winforms",
        "app.update",
        "pystray", "pystray._win32", "PIL", "PIL.Image",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter", "unittest", "pydoc", "doctest",
        "matplotlib", "numpy", "pandas", "scipy",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="personal-finance",
    debug=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "desktop" / "app_icon.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="personal-finance",
)
