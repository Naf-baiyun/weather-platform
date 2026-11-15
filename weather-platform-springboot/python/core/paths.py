# -*- coding: utf-8 -*-
"""统一路径：数据缓存与出图结果都按数据源分子目录。"""
from pathlib import Path

PYTHON_ROOT = Path(__file__).resolve().parents[1]


def data_dir(source="ecmwf"):
    path = PYTHON_ROOT / "data" / source
    path.mkdir(parents=True, exist_ok=True)
    return path


def output_dir(source="ecmwf"):
    path = PYTHON_ROOT / "output" / source
    path.mkdir(parents=True, exist_ok=True)
    return path


def png_name(date, hour, step, product, area, resol, prefix="ifs"):
    """按数据源生成文件名；ECMWF 沿用交接前的 `ifs_` 前缀，GFS 用 `gfs_`。"""
    return f"{prefix}_{date:%Y%m%d}_{hour:02d}UTC_f{step:03d}_{product}_{area}_{resol}.png"


def gif_name(date, hour, first_step, last_step, product, area, resol, prefix="ifs"):
    """多时效 GIF 动画命名：时效段替换单时效位，扩展名 gif。"""
    return (f"{prefix}_{date:%Y%m%d}_{hour:02d}UTC_"
            f"f{first_step:03d}-{last_step:03d}_{product}_{area}_{resol}.gif")
