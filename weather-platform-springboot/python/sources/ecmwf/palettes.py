# -*- coding: utf-8 -*-
"""兼容导入：色板已提升到 `sources.shared.palettes`，ECMWF / GFS 共用一份。

原有的 `from ..palettes import ...` 样式脚本无需改动；新代码请直接从
`sources.shared.palettes` 导入。
"""
from sources.shared.palettes import (  # noqa: F401
    CMA_PRECIP_COLORS, CAPE_COLORS, MOISTURE_STOPS, PRECIP_COLORS,
    PRECIP_OVER_COLOR, T2M_ANCHORS, T2M_TICKS, T2M_VMAX, T2M_VMIN,
    WIND10_STOPS, WIND_SPEED_STOPS,
    discrete, gradient, normalized, temperature_cmap,
)

__all__ = [
    "CMA_PRECIP_COLORS", "CAPE_COLORS", "MOISTURE_STOPS", "PRECIP_COLORS",
    "PRECIP_OVER_COLOR", "T2M_ANCHORS", "T2M_TICKS", "T2M_VMAX", "T2M_VMIN",
    "WIND10_STOPS", "WIND_SPEED_STOPS",
    "discrete", "gradient", "normalized", "temperature_cmap",
]
