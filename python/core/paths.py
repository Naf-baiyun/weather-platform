# -*- coding: utf-8 -*-
"""统一路径：数据缓存与出图结果都按数据源分子目录。"""
from pathlib import Path

PYTHON_ROOT = Path(__file__).resolve().parents[1]


def data_dir(source="ecmwf"):
    # 只算路径不建目录：缓存查找是 glob 式的（目录不存在返回空），
    # 真正落盘时由下载层 mkdir——离线/失效请求不会留下空目录
    return PYTHON_ROOT / "data" / source


def output_dir(source="ecmwf"):
    path = PYTHON_ROOT / "output" / source
    path.mkdir(parents=True, exist_ok=True)
    return path


def product_output_dir(source, date, hour, area, product):
    """出图结果五级目录：output/{数据源}/{起报日期}/{起报时次}z/{区域}/{产品名}/。

    区域层取 area_tag（预设区域 ID / bbox 标签 / 台风编号），同一批起报下
    多区域出图互不混放。Java 侧按此约定取图（如 gfs/20261123/00z/china/t2m/）；
    滚动删除按日期目录整体清掉即可。文件名也含日期与区域，与目录信息一致。
    """
    path = (output_dir(source) / f"{date:%Y%m%d}"
            / f"{int(hour):02d}z" / str(area) / str(product))
    path.mkdir(parents=True, exist_ok=True)
    return path


def png_name(date, hour, step, product, area, resol, prefix="ifs"):
    """按数据源生成文件名；ECMWF 沿用交接前的 `ifs_` 前缀，GFS 用 `gfs_`。

    文件名 = 日期在前、起报时次在后（`{YYYYMMDD}_{HH}UTC`），跨天文件在同一
    产品目录下并存，不互相覆盖；旧文件清理由调用方滚动删除。
    """
    return f"{prefix}_{date:%Y%m%d}_{hour:02d}UTC_f{step:03d}_{product}_{area}_{resol}.png"


def gif_name(date, hour, first_step, last_step, product, area, resol, prefix="ifs"):
    """多时效 GIF 动画命名：时效段替换单时效位，扩展名 gif；日期规则与 PNG 一致。"""
    return (f"{prefix}_{date:%Y%m%d}_{hour:02d}UTC_"
            f"f{first_step:03d}-{last_step:03d}_{product}_{area}_{resol}.gif")
