# -*- coding: utf-8 -*-
"""GFS 产品配方：同类型产品直接引用共享的图层组合，不另写一套顺序。

与 ECMWF 的菜单差异只在降水（APCP 是时段累积量，无 3h 差分/小时雨强）
和 GFS 独有的 msl；降雪用 WEASD（从起报累积，与 EC 的 sf 同口径），
snow_accum/snow_3h/snow_depth 与 EC 同名同画法。
"""
from core.spec import ProductSpec, register_product
from sources.shared.common_styles import COMMON_PRODUCT_LAYERS as C
from . import fields

PL_LEVELS = fields.PL_LEVELS

PRODUCTS = (
    # ---------------------------------------------------------------- 地面要素
    ("t2m", "2米温度", C["t2m"]),
    ("wind10", "10米风场与海平面气压", C["wind10"]),
    ("wind10_rain", "海平面气压与短时降水", C["wind10_rain"]),
    ("msl", "海平面气压", ("msl_contour",)),    # GFS 独有：纯等压线产品
    ("sp", "海平面气压", C["sp"]),
    ("cape", "对流有效位能", C["cape"]),
    # ---------------------------------------------------------------- 降水（APCP 时段累积量，口径与 ECMWF 不同）
    ("rain24", "24小时累积降水", C["rain_accum"]),
    ("rain6h", "最近6小时降水", C["rain_interval"]),
    # ---------------------------------------------------------------- 高空
    ("dt850", "850 hPa 24 小时变温", C["dt850"]),
    ("pwat", "整层可降水量", ("pwat_fill",)),
    ("qdiv850", "850 hPa 水汽通量散度", ("qdiv850_fill",)),
    ("qdiv700", "700 hPa 水汽通量散度", ("qdiv700_fill",)),
    # ---------------------------------------------------------------- 地面成品量
    ("gust", "10米阵风", C["gust"]),
    ("ptype", "降水相态", ("ptype_fill",)),
    # GFS 独有：相态 × 6h 平均雨强（与 TT 图同口径），可叠等压线/H-L
    ("ptype_rate", "降水相态×6h平均雨强", ("ptype_rate_fill", "msl_contour", "msl_extrema")),
    # ---------------------------------------------------------------- 强天气与对流诊断（两源通用）
    ("dpt", "2米露点", C["dpt"]),
    ("omega500", "500 hPa 垂直速度", C["omega500"]),
    ("omega700", "700 hPa 垂直速度", C["omega700"]),
    ("shear06", "深层风切变（0-6 km）", C["shear06"]),
    # ---------------------------------------------------------------- GFS 独有强天气成品量
    ("cin", "对流抑制 CIN", C["cin"]),
    ("lftx", "最佳抬升指数", C["lftx"]),
    ("hlcy", "0-3 km 风暴相对螺旋度", C["hlcy"]),
    ("refc", "组合反射率", C["refc"]),
    # ---------------------------------------------------------------- 冻结高度与雪（冷色色阶）
    ("hzero", "0°C 层高度（冻结高度）", C["hzero"]),
    ("snow_accum", "累积降雪（起报至预报时效）", C["snow_accum"]),
    ("snow_3h", "最近 3 小时降雪量", C["snow_interval"]),
    ("snow_depth", "积雪深度", C["snow_depth"]),
)

for _name, _title, _layers in PRODUCTS:
    register_product(ProductSpec(name=_name, title=_title, layers=_layers))

# ---------------------------------------------------------------- 气压层：A 套（风速填色 + 高度场 + 风羽）/ B 套（高度场 + 降水填色 + 风羽）
for _level in PL_LEVELS:
    register_product(ProductSpec(
        name=f"wind{_level}",
        title=f"{_level} hPa 风场与高度场",
        layers=(f"wspd{_level}_fill", f"gh{_level}_contour",
                f"uv{_level}_barbs")))
    register_product(ProductSpec(
        name=f"wind{_level}_rain",
        title=f"{_level} hPa 高度场与短时降水",
        layers=(f"gh{_level}_contour", "tp_interval_fill", f"uv{_level}_barbs")))

# ---------------------------------------------------------------- 水汽通量（与 ECMWF 同名同组合：填色 + 水汽风矢箭头）
for _level in (925, 850, 700):
    register_product(ProductSpec(
        name=f"qflux{_level}",
        title=f"{_level} hPa 水汽通量与水汽风",
        layers=(f"qflux{_level}_fill", f"quv{_level}_quiver")))

# ---------------------------------------------------------------- 相对湿度（填色 + 该层风羽）
for _level in (925, 850, 700, 500):
    register_product(ProductSpec(
        name=f"rh{_level}",
        title=f"{_level} hPa 相对湿度与风",
        layers=(f"r{_level}_fill", f"uv{_level}_barbs")))

# 比湿填色 + 风羽：925/850/700/500/200 各层同配方（与 ECMWF 同名同组合）
for _level in PL_LEVELS:
    register_product(ProductSpec(
        name=f"shum{_level}", title=f"{_level} hPa 比湿与风",
        layers=(f"q{_level}_fill", f"uv{_level}_barbs")))
