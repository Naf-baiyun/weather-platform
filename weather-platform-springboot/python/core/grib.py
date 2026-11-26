# -*- coding: utf-8 -*-
"""GRIB2 通用读取：两家模式都是 GRIB2、0~360°E 升序经度 / 纬度降序的规则经纬网格。

放在 core 是因为它是「读文件 + 裁网格」，不含任何一家的请求语法或单位口径；
取数、缓存、单位换算仍由各数据源适配器负责。
"""
import xarray as xr


def pick_var(grib_path, names):
    """cfgrib 不暴露 shortName 时按 data_vars 变量名匹配。"""
    names = tuple(names)
    with xr.open_dataset(grib_path, engine="cfgrib",
                         backend_kwargs={"indexpath": ""}) as ds:
        for name, da in ds.data_vars.items():
            if name in names or da.attrs.get("shortName") in names:
                return da.load()  # load 后文件句柄关闭仍可用
    raise KeyError(f"{names} not found in {grib_path}")


def crop(da, area):
    """按区域裁剪；ECMWF / GFS 都是经度 0~360°E 升序、纬度 90~-90°N 降序。"""
    return da.sel(longitude=slice(area["lon"][0], area["lon"][1]),
                  latitude=slice(area["lat"][1], area["lat"][0]))


def valid_grib(path):
    """残片判定：读前 4 字节验 GRIB 魔数。

    不能用体积阈值——全零/全掩码的场（如无冰粒时的 CICEP）经压缩后
    只有百来字节，是合法消息；下载残片和错误页则一定不是 GRIB 头。
    """
    try:
        with open(path, "rb") as fh:
            return fh.read(4) == b"GRIB"
    except OSError:
        return False
