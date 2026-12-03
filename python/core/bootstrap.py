# -*- coding: utf-8 -*-
"""运行前环境引导：把 <env>/Library/bin 注入 PATH，解决 eccodes DLL 找不到。

必须在 import cartopy / xarray / cfgrib / ecmwf.opendata 之前导入。
Java 用 ProcessBuilder 直调解释器 exe 即可，不需要 activate 环境。
"""
import os
import sys
from pathlib import Path

_ENV_BIN = Path(sys.executable).resolve().parent / "Library" / "bin"
if _ENV_BIN.exists():
    os.environ["PATH"] = str(_ENV_BIN) + os.pathsep + os.environ.get("PATH", "")

# 日志与 PLOT_RESULT 统一 UTF-8，Java ProcessBuilder 按 UTF-8 读取即可
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
