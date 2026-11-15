# -*- coding: utf-8 -*-
"""气压层风速：只填 ≥6 m/s 的大值区，低于阈值的区域完全透明。

官方 index 只给 u/v 分量，风速由 fields.py 的 wspd{level} 派生；
levels 从 6 起、extend="max"，contourf 不会为低于首档的数值生成多边形，
所以弱风区保持底图原样，突出「风速大于 6 m/s 的区域」。
色阶不用紫色，避免与 500 hPa 588 线以上的深紫色等值线混淆。
"""
import numpy as np
from matplotlib.colors import Normalize

from core.spec import LayerSpec, register_layer
from .. import fields
from ..palettes import WIND_SPEED_STOPS, normalized

THRESHOLD = 6.0
VMAX = 40.0
LEVELS = np.arange(THRESHOLD, VMAX + 2, 2, dtype=float)      # 6, 8, ..., 40
NORM = Normalize(vmin=THRESHOLD, vmax=VMAX)
CMAP = normalized("wspd_above6", WIND_SPEED_STOPS, THRESHOLD, VMAX)
TICKS = np.arange(THRESHOLD, VMAX + 1, 4, dtype=float)


def _register(level):
    register_layer(LayerSpec(
        name=f"wspd{level}_fill", field=f"wspd{level}", kind="contourf",
        levels=LEVELS, cmap=CMAP, norm=NORM, extend="max",
        alpha=0.82, zorder=1, colorbar=True,
        colorbar_label=f"{level} hPa 风速 ≥ {THRESHOLD:g} m/s（m/s）",
        colorbar_ticks=TICKS,
        label=f"{level} hPa 风速 ≥ {THRESHOLD:g} m/s 填色"))


for _level in fields.PL_LEVELS:
    _register(_level)
