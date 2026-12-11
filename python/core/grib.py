# -*- coding: utf-8 -*-
"""GRIB2 通用读取：两家模式都是 GRIB2、0~360°E 升序经度 / 纬度降序的规则经纬网格。

放在 core 是因为它是「读文件 + 裁网格」，不含任何一家的请求语法或单位口径；
取数、缓存、单位换算仍由各数据源适配器负责。
"""
import threading

import xarray as xr

# eccodes 的模板定义是惰性加载，且 pip 轮子未开线程支持（ENABLE_THREADS）：
# 多线程并发**首次**解码同一数据表示模板时（ECMWF/GFS 全部字段都是 CCSDS 的
# template.7.42），定义加载互相竞争 → "no definitions found" / flex scanner
# fatal 直接杀进程。下载保持多线程并发（网络才是瓶颈），解码在此串行化。
DECODE_LOCK = threading.Lock()


def pick_var(grib_path, names):
    """cfgrib 不暴露 shortName 时按 data_vars 变量名匹配。"""
    names = tuple(names)
    with DECODE_LOCK, xr.open_dataset(grib_path, engine="cfgrib",
                                      backend_kwargs={"indexpath": ""}) as ds:
        for name, da in ds.data_vars.items():
            if name in names or da.attrs.get("shortName") in names:
                return da.load()  # load 后文件句柄关闭仍可用；load 在锁内完成解码
    raise KeyError(f"{names} not found in {grib_path}")


def crop(da, area):
    """按区域裁剪；ECMWF / GFS 都是经度 0~360°E 升序、纬度 90~-90°N 降序。

    边界外扩一整个格距：contourf 的填色域只覆盖到最外圈**格点**为止，
    只外扩半格时框边与格点之间（如 bbox=109.4、首格点=109.5）仍会露出
    一条白边；外扩一整格让填色域越过地图框，框外多余部分被 axes 范围裁掉。
    """
    def axis(lo, hi, coord):
        values = da[coord].values
        step = (abs(float(values[1] - values[0])) if values.size > 1 else 0.0)
        pad = step + 1e-6
        a, b = lo - pad, hi + pad
        return slice(a, b) if values[0] <= values[-1] else slice(b, a)

    return da.sel(longitude=axis(area["lon"][0], area["lon"][1], "longitude"),
                  latitude=axis(area["lat"][0], area["lat"][1], "latitude"))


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
