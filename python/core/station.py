# -*- coding: utf-8 -*-
"""单站取值：把格点场（含集合成员维度）插值到指定经纬度。

不依赖 scipy：规则经纬网格上直接做双线性插值，经度按 0~360°E 处理。
集合字段的 DataArray 带 number 维度，插值后得到 {成员号: 值}；确定性
字段（oper）没有 number 维度，插值结果只有一个标量。
"""
from dataclasses import dataclass, field as dc_field
from typing import Dict, Tuple

import numpy as np


@dataclass
class EnsembleSeries:
    """一个单站集合要素的完整时序：成员×时效 + 确定性对比线。"""
    name: str                              # 字段名 ens_t2m / ens_tp
    label: str                             # 中文名
    units: str                             # °C / mm
    station: str                           # 站名（深圳）
    lat: float
    lon: float
    steps: Tuple[int, ...]
    members: Dict[int, Tuple[float, ...]] = dc_field(default_factory=dict)
    control: Tuple[float, ...] = ()
    init: Tuple[int, int] = ()             # (date, hour) 字符串由 plot 层格式化
    resol: str = ""


def _bracket(coords, value):
    """升序坐标上找 value 的左右格点索引与小数位置，越界夹到边界。"""
    i = int(np.searchsorted(coords, value, side="right")) - 1
    i = max(0, min(i, len(coords) - 2))
    span = float(coords[i + 1]) - float(coords[i])
    t = (float(value) - float(coords[i])) / span if span else 0.0
    return i, float(np.clip(t, 0.0, 1.0))


def point_values(da, lat, lon):
    """双线性插值到 (lat, lon)，返回 numpy 数组。

    输入维度可为 (number, lat, lon) 或 (lat, lon)，输出维度为其去掉
    空间两维后的剩余部分（集合=(n_members,)，确定性=(1,)）。
    """
    longitude = np.asarray(da.longitude.values, dtype=float)
    latitude = np.asarray(da.latitude.values, dtype=float)
    values = np.asarray(da.values, dtype=float)
    target_lon = float(lon) % 360.0
    target_lat = float(lat)

    ix, tx = _bracket(longitude, target_lon)
    if latitude[0] > latitude[-1]:           # 官方网格纬度降序，翻成升序
        values = values[..., ::-1, :]
        latitude = latitude[::-1]
    iy, ty = _bracket(latitude, target_lat)
    cell = values[..., iy:iy + 2, ix:ix + 2]
    out = ((1 - ty) * (1 - tx) * cell[..., 0, 0]
           + (1 - ty) * tx * cell[..., 0, 1]
           + ty * (1 - tx) * cell[..., 1, 0]
           + ty * tx * cell[..., 1, 1])
    return np.atleast_1d(out)


def member_matrix(series):
    """{成员号: 时序} → (n_members, n_steps) 数组，成员号升序、缺值 NaN。"""
    numbers = sorted(series.members)
    return np.array([series.members[n] for n in numbers], dtype=float)
