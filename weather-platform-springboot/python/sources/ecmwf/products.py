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
    name="sp", title="地面气压与 500 hPa 高度场",
    layers=("sp_isobar", "gh500_contour")))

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
for _level in fields.PL_LEVELS:
    register_product(ProductSpec(
        name=f"wind{_level}",
        title=f"{_level} hPa 风场、降水与高度场",
        layers=(f"gh{_level}_contour", "tp_fill", f"uv{_level}_barbs")))

# 水汽通量：925 / 850 / 700 hPa，低层水汽输送与暴雨分析标准层次
for _level in (925, 850, 700):
    register_product(ProductSpec(
        name=f"qflux{_level}",
        title=f"{_level} hPa 水汽通量与水汽风",
        layers=(f"qflux{_level}_fill", f"quv{_level}_barbs")))

# ---------------------------------------------------------------- 变温（时段诊断量）
register_product(ProductSpec(
    name="dt850", title="850 hPa 24 小时变温", layers=C["dt850"]))

# ---------------------------------------------------------------- 台风（BUFR 轨迹，非格点场）
register_product(ProductSpec(
    name="tc_track", title="热带气旋集合轨迹", layers=("tc_track",)))
