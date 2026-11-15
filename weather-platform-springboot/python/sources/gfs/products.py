# -*- coding: utf-8 -*-
"""GFS 产品配方：同类型产品直接引用共享的图层组合，不另写一套顺序。

与 ECMWF 的菜单差异只在降水（APCP 是时段累积量，无 3h 差分/小时雨强）
和 GFS 独有的 msl / t2m_msl；其余产品同名同画法。
"""
from core.spec import ProductSpec, register_product
from sources.shared.common_styles import COMMON_PRODUCT_LAYERS as C, T2M_LAYERS
from . import fields

PL_LEVELS = fields.PL_LEVELS

PRODUCTS = (
    # ---------------------------------------------------------------- 地面要素
    ("t2m", "2米温度", C["t2m"]),
    ("wind10", "10米风场", C["wind10"]),
    ("t2m_msl", "2米温度与海平面气压", T2M_LAYERS + ("msl_contour",)),
    ("msl", "海平面气压", ("msl_contour",)),
    ("sp", "地面气压与 500 hPa 高度场", ("sp_isobar", "gh500_contour")),
    ("cape", "对流有效位能", C["cape"]),
    # ---------------------------------------------------------------- 降水（APCP 时段累积量，口径与 ECMWF 不同）
    ("rain24", "24小时累积降水", C["rain_accum"]),
    ("rain6h", "最近6小时降水", C["rain_interval"]),
    # ---------------------------------------------------------------- 高空
    ("ht", "500 hPa 高度与 850 hPa 温度", C["ht"]),
    ("dt850", "850 hPa 24 小时变温", C["dt850"]),
)

for _name, _title, _layers in PRODUCTS:
    register_product(ProductSpec(name=_name, title=_title, layers=_layers))

# ---------------------------------------------------------------- 气压层综合图（与 ECMWF 同名同组合）
for _level in PL_LEVELS:
    register_product(ProductSpec(
        name=f"wind{_level}",
        title=f"{_level} hPa 风场、降水与高度场",
        layers=(f"gh{_level}_contour", "tp_fill", f"uv{_level}_barbs")))

# ---------------------------------------------------------------- 水汽通量（与 ECMWF 同名同组合）
for _level in (925, 850, 700):
    register_product(ProductSpec(
        name=f"qflux{_level}",
        title=f"{_level} hPa 水汽通量与水汽风",
        layers=(f"qflux{_level}_fill", f"quv{_level}_barbs")))
