# -*- coding: utf-8 -*-
"""产品配方 = 有序图层名列表。单要素、叠图都只是配方的长度不同。"""
from core.spec import ProductSpec, register_product
from sources.shared.common_styles import COMMON_PRODUCT_LAYERS as C
from . import fields

# ---------------------------------------------------------------- 地面要素
register_product(ProductSpec(name="t2m", title="2米温度", layers=C["t2m"]))

register_product(ProductSpec(
    name="wind10", title="10米风场", layers=C["wind10"]))

register_product(ProductSpec(
    name="sp", title="海平面气压与 500 hPa 高度场",
    layers=("msl_fill", "msl_gray_contour", "gh500_contour", "msl_extrema")))

register_product(ProductSpec(
    name="cape", title="最不稳定对流有效位能（MUCAPE）", layers=C["cape"]))

# ---------------------------------------------------------------- 降水
register_product(ProductSpec(
    name="rain_accum", title="累积降水（起报至预报时效）",
    layers=C["rain_accum"]))

# 累积量做时效差分得到时段降水，再除以窗口得到小时雨强；窗口见 fields.PRECIP_WINDOW_HOURS
register_product(ProductSpec(
    name="rain_3h", title=f"最近 {fields.PRECIP_WINDOW_HOURS} 小时降水量",
    layers=C["rain_interval"]))

register_product(ProductSpec(
    name="rain_hourly",
    title=f"小时雨强（最近 {fields.PRECIP_WINDOW_HOURS}h 平均）",
    layers=("tprate_fill",)))

# ---------------------------------------------------------------- 高空
# 各气压层综合图：该层高度场（气压场）+ 累积降水 + 该层风场
# 另有只含高度场（气压）+ 风旗的版本，去掉降水填色，给不需要降水的场景用
for _level in fields.PL_LEVELS:
    register_product(ProductSpec(
        name=f"wind{_level}",
        title=f"{_level} hPa 风场、降水与高度场",
        layers=(f"gh{_level}_contour", "tp_fill", f"uv{_level}_barbs")))
    register_product(ProductSpec(
        name=f"wind{_level}_analysis",
        title=f"{_level} hPa 高度场与风场",
        layers=(f"gh{_level}_contour", f"uv{_level}_barbs")))

# 水汽通量：925 / 850 / 700 hPa，低层水汽输送与暴雨分析标准层次
for _level in (925, 850, 700):
    register_product(ProductSpec(
        name=f"qflux{_level}",
        title=f"{_level} hPa 水汽通量与水汽风",
        layers=(f"qflux{_level}_fill", f"quv{_level}_barbs")))

# ---------------------------------------------------------------- 变温（时段诊断量）
register_product(ProductSpec(
    name="dt850", title="850 hPa 24 小时变温", layers=C["dt850"]))

# ---------------------------------------------------------------- 低层水汽诊断（与 qflux 成套）
register_product(ProductSpec(
    name="rh850", title="850 hPa 相对湿度与风",
    layers=("r850_fill", "uv850_barbs")))

register_product(ProductSpec(
    name="rh700", title="700 hPa 相对湿度与风",
    layers=("r700_fill", "uv700_barbs")))

register_product(ProductSpec(
    name="shum850", title="850 hPa 比湿与风",
    layers=("q850_contour", "uv850_barbs")))

# 整层可降水量：暴雨潜势的整柱指标
register_product(ProductSpec(
    name="pwat", title="整层可降水量", layers=("pwat_fill",)))

# 水汽通量散度：辐合（负值，蓝色）与暴雨落区对应
for _level in (850, 700):
    register_product(ProductSpec(
        name=f"qdiv{_level}",
        title=f"{_level} hPa 水汽通量散度",
        layers=(f"qdiv{_level}_fill",)))

# ---------------------------------------------------------------- 地面成品量
register_product(ProductSpec(
    name="gust", title="10米阵风", layers=("gust_fill",)))

register_product(ProductSpec(
    name="ptype", title="降水相态", layers=("ptype_fill",)))

# ---------------------------------------------------------------- 高空流场（位势高度 + 浅色风速色标 + 风矢箭头）
register_product(ProductSpec(
    name="jet200", title="200 hPa 高空流场",
    layers=("wspd200_fill", "gh200_contour", "uv200_quiver")))

# ---------------------------------------------------------------- 台风（BUFR 轨迹，非格点场）
register_product(ProductSpec(
    name="tc_track", title="热带气旋集合轨迹", layers=("tc_track",)))
