# -*- coding: utf-8 -*-
"""产品配方 = 有序图层名列表。单要素、叠图都只是配方的长度不同。

风产品两套口径（层名组合见 common_styles.COMMON_PRODUCT_LAYERS）：
    A 套（wind*）：气压场 + 风场 —— 等压（高）度线 + 该层风羽；
    B 套（*_rain）：气压场 + 降水场 —— 等压（高）度线 + 累积降水填色。
"""
from core.spec import ProductSpec, register_product
from sources.shared.common_styles import COMMON_PRODUCT_LAYERS as C
from . import fields

PL_LEVELS = fields.PL_LEVELS

# ---------------------------------------------------------------- 地面要素
register_product(ProductSpec(name="t2m", title="2米温度", layers=C["t2m"]))

# A 套：气压场 + 风场
register_product(ProductSpec(
    name="wind10", title="10米风场与海平面气压", layers=C["wind10"]))

# B 套：气压场 + 短时降水场（EC 最近 3h 差分，step >= 3）
register_product(ProductSpec(
    name="wind10_rain", title="海平面气压与短时降水", layers=C["wind10_rain"]))

register_product(ProductSpec(name="sp", title="海平面气压", layers=C["sp"]))

register_product(ProductSpec(
    name="cape", title="最不稳定对流有效位能（MUCAPE）", layers=C["cape"]))

# ---------------------------------------------------------------- 降水
register_product(ProductSpec(
    name="rain_accum", title="累积降水（起报至预报时效）",
    layers=C["rain_accum"]))

# 累积量做时效差分得到时段降水；小时雨强产品已下线（与 rain_3h 同一份数据
# 只差 ÷3，易误读成瞬时雨强），tprate 字段与 tprate_fill 图层仍注册，可自由叠图
register_product(ProductSpec(
    name="rain_3h", title=f"最近 {fields.PRECIP_WINDOW_HOURS} 小时降水量",
    layers=C["rain_interval"]))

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

# ---------------------------------------------------------------- 水汽通量：通量模填色 + 水汽风矢箭头
# 风旗版图层（quv{层}_barbs）保留注册，可 --layers 自由叠图
for _level in (925, 850, 700):
    register_product(ProductSpec(
        name=f"qflux{_level}",
        title=f"{_level} hPa 水汽通量与水汽风",
        layers=(f"qflux{_level}_fill", f"quv{_level}_quiver")))

# ---------------------------------------------------------------- 变温（时段诊断量）
register_product(ProductSpec(
    name="dt850", title="850 hPa 24 小时变温", layers=C["dt850"]))

# ---------------------------------------------------------------- 相对湿度（填色 + 该层风羽）
for _level in (925, 850, 700, 500):
    register_product(ProductSpec(
        name=f"rh{_level}",
        title=f"{_level} hPa 相对湿度与风",
        layers=(f"r{_level}_fill", f"uv{_level}_barbs")))

# 比湿填色 + 风羽：925/850/700/500/200 各层同配方，范围见 common_styles 的 q_fill_levels
for _level in PL_LEVELS:
    register_product(ProductSpec(
        name=f"shum{_level}", title=f"{_level} hPa 比湿与风",
        layers=(f"q{_level}_fill", f"uv{_level}_barbs")))

# ---------------------------------------------------------------- 整层可降水量
register_product(ProductSpec(
    name="pwat", title="整层可降水量", layers=("pwat_fill",)))

# 水汽通量散度：辐合（负值，蓝色）与暴雨落区对应
for _level in (850, 700):
    register_product(ProductSpec(
        name=f"qdiv{_level}",
        title=f"{_level} hPa 水汽通量散度",
        layers=(f"qdiv{_level}_fill",)))

# ---------------------------------------------------------------- 地面成品量
# 阵风填色 + 10m 风羽：填色是阵风极值，风羽是 10m 平均风（业务图惯例组合）
register_product(ProductSpec(
    name="gust", title="10米阵风", layers=C["gust"]))

register_product(ProductSpec(
    name="ptype", title="降水相态", layers=("ptype_fill",)))

# ---------------------------------------------------------------- 强天气与对流诊断（两源通用）
register_product(ProductSpec(name="dpt", title="2米露点", layers=C["dpt"]))

register_product(ProductSpec(
    name="omega500", title="500 hPa 垂直速度", layers=C["omega500"]))

register_product(ProductSpec(
    name="omega700", title="700 hPa 垂直速度", layers=C["omega700"]))

register_product(ProductSpec(
    name="shear06", title="深层风切变（0-6 km）", layers=C["shear06"]))

# ---------------------------------------------------------------- 冻结高度与雪（冷色色阶）
register_product(ProductSpec(
    name="hzero", title="0°C 层高度（冻结高度）", layers=C["hzero"]))

register_product(ProductSpec(
    name="snow_accum", title="累积降雪（起报至预报时效）",
    layers=C["snow_accum"]))

register_product(ProductSpec(
    name="snow_3h", title=f"最近 {fields.PRECIP_WINDOW_HOURS} 小时降雪量",
    layers=C["snow_interval"]))

register_product(ProductSpec(
    name="snow_depth", title="积雪深度", layers=C["snow_depth"]))

# ---------------------------------------------------------------- 台风（BUFR 轨迹，非格点场）
register_product(ProductSpec(
    name="tc_track", title="热带气旋集合轨迹", layers=("tc_track",)))
