# -*- coding: utf-8 -*-
"""ECMWF 字段目录：GRIB 请求参数 + 单位换算，新增要素在这里加一行。

命名规则：
    地面层用业务短名（t2m / u10 / sp）；
    气压层用「变量+层次」（u850 / q700 / gh500），字段名、缓存前缀、levelist 一致。

实测官方 index（2026-11-13 18UTC，0.25° 与 0.1° 一致）：IFS oper 开放数据
不提供 2sh，也不提供 surface-based cape，只提供 mucape。因此
    cape  产品的数据源是 mucape，字段名/缓存前缀也用 mucape，不让缓存名说谎
"""
import numpy as np

from core.spec import FieldSpec, register_field
from sources.shared.derive import (accumulation_difference, bulk_shear,
                                   flux_divergence, freezing_level_height,
                                   magnitude, temperature_tendency,
                                   vapour_flux_component, wind_speed)
from .derived import precipitation_amount, precipitation_rate

# 气压层统一口径（EC/GFS 一致，用户拍板 2026-12-09）：十层 1000~100 hPa。
# 官方 pl 全集 t/r/u/v/w/q/gh 每层全有（f024 index 实测）；10 hPa 不注册
# ——u10/v10 字段名与地面"10米风"冲突，且 RH 在平流层顶无意义
PL_LEVELS = (1000, 925, 850, 700, 600, 500, 400, 300, 200, 100)

# GRIB 原始单位 → 业务显示单位，集中定义避免魔法数字散落在各条注册项里
KELVIN_OFFSET = 273.15
MM_PER_M = 1000.0
PA_PER_HPA = 100.0
GP_PER_DAGPM = 10.0                 # 位势 m²/s² → dagpm
G_PER_KG = 1000.0
PERCENT = 100.0

# 实测（2026-11-14 00UTC，0p25）：tp 的 GRIB 元数据是
#   stepType=accum, startStep=0, endStep=step，即「从起报累积到该时效」；
#   可用时效是 3 小时步长（f001 / f023 返回 404）。因此最小差分窗口是 3h，
#   由此得到的「小时降水」是最近 3 小时的平均雨强，不是 1 小时瞬时降水。
PRECIP_WINDOW_HOURS = 3


def rescale(da, factor, threshold=1.5):
    """按数据量级判断是否换算，兼容 GRIB 的两种常见编码。

    比湿可能是 kg/kg，也可能是 g/kg。最大值不超过 threshold 时认为需要
    乘 factor，否则原样返回。避免把已经是 g/kg 的数据再乘 1000 画出一片纯色。
    """
    return da * factor if float(np.nanmax(da.values)) <= threshold else da


def to_g_per_kg(da):
    """kg/kg → g/kg（已经是 g/kg 时原样返回）。"""
    return rescale(da, G_PER_KG)


def to_percent(da):
    """比例 → %（已是 0-100 时原样返回）。"""
    return rescale(da, PERCENT)


def to_celsius(da):
    """K → °C。"""
    return da - KELVIN_OFFSET


def to_mm(da):
    """m → mm（ECMWF 的 tp 原始单位是 m 水柱）。"""
    return da * MM_PER_M


def to_hpa(da):
    """Pa → hPa。"""
    return da / PA_PER_HPA


def to_dagpm(da):
    """m²/s² → dagpm（位势高度按 10 换算，气象业务惯用单位）。"""
    return da / GP_PER_DAGPM


# ---------------------------------------------------------------- 地面层
register_field(FieldSpec(
    name="t2m", prefix="t2m", param="2t", levtype="sfc",
    grib_names=("2t", "t2m"), to_display=to_celsius,
    units="°C", label="2米温度"))

register_field(FieldSpec(
    name="u10", prefix="u10", param="10u", levtype="sfc",
    grib_names=("u10", "10u"), units="m/s", label="10米 U 风"))

register_field(FieldSpec(
    name="v10", prefix="v10", param="10v", levtype="sfc",
    grib_names=("v10", "10v"), units="m/s", label="10米 V 风"))

# 10米风速：官方只给 u/v，风速现场合成；wind10 产品的填色数据源
register_field(FieldSpec(
    name="wspd10", requires=("u10", "v10"), derive=wind_speed("u10", "v10"),
    units="m/s", label="10米风速（由 u/v 合成）"))

register_field(FieldSpec(
    name="tp", prefix="tp", param="tp", levtype="sfc",
    grib_names=("tp",), to_display=to_mm,
    units="mm", label="累积降水（起报至该时效）"))

# ---------------------------------------------------------------- 集合预报（enfo/ef 流）
# 50 个扰动成员打包在同一 GRIB 消息组里（cfgrib 读出 number 维度），
# 控制预报在 oper 流，单站集合图另行加载 t2m/tp 作对比线。
# selector 的前两项被 source.request_of 映射为 MARS 的 stream/type。
register_field(FieldSpec(
    name="ens_t2m", prefix="ens_t2m", param="2t", levtype="sfc",
    grib_names=("2t", "t2m"), to_display=to_celsius,
    units="°C", label="集合2米温度",
    selector=("enfo", "pf"), data_format="grib_ens"))

register_field(FieldSpec(
    name="ens_tp", prefix="ens_tp", param="tp", levtype="sfc",
    grib_names=("tp",), to_display=to_mm,
    units="mm", label="集合累积降水",
    selector=("enfo", "pf"), data_format="grib_ens"))

register_field(FieldSpec(
    name="msl", prefix="msl", param="msl", levtype="sfc",
    grib_names=("msl",), to_display=to_hpa,
    units="hPa", label="海平面气压"))

register_field(FieldSpec(
    name="sp", prefix="sp", param="sp", levtype="sfc",
    grib_names=("sp",), to_display=to_hpa,
    units="hPa", label="地面气压"))

register_field(FieldSpec(
    name="mucape", prefix="mucape", param="mucape", levtype="sfc",
    grib_names=("mucape", "cape"), units="J/kg",
    label="最不稳定对流有效位能（MUCAPE）"))

# 10 米阵风：官方成品量，单位与风速一致，无需换算。
# MARS 请求名是 10fg，cfgrib 读出的变量名是 fg10（ecCodes shortName），两者都要匹配
register_field(FieldSpec(
    name="gust", prefix="gust", param="10fg", levtype="sfc",
    grib_names=("gust", "fg10", "10fg"), units="m/s", label="10米阵风"))

# 整层可降水量：tcwv 单位 kg/m²，数值上等于 mm 水柱
register_field(FieldSpec(
    name="pwat", prefix="pwat", param="tcwv", levtype="sfc",
    grib_names=("pwat", "tcwv"), units="mm", label="整层可降水量"))


def _ptype_code_to_category(da):
    """WMO 4680 天气现象码 → 相态码：0 无 / 1 雨 / 2 冻雨 / 3 冰粒 / 4 雪。

    1 雨与 2 雷暴归入雨；缺测（NaN/缺测码）落到 else 即无降水。
    """
    v = np.asarray(da.values, dtype=float)
    out = np.zeros_like(v)
    out[np.isclose(v, 1) | np.isclose(v, 2)] = 1
    out[np.isclose(v, 3)] = 2
    out[np.isclose(v, 4)] = 3
    out[np.isclose(v, 5)] = 4
    return da.copy(data=out)


# 降水相态：官方给 WMO 4680 分类码，映射成统一相态码供分类填色
register_field(FieldSpec(
    name="ptype", prefix="ptype", param="ptype", levtype="sfc",
    grib_names=("ptype",), to_display=_ptype_code_to_category,
    units="", label="降水相态"))


# ---------------------------------------------------------------- 降水：累积量 → 时段量 → 小时雨强
# 两个时效共用 prefix="tp"，靠文件名里的 f{step} 区分；step_delta 由编排层
# 加到 --step 上，并强制两个时效同一 init。派生字段不额外下载 GRIB。
register_field(FieldSpec(
    name="tp_t0", prefix="tp", param="tp", levtype="sfc",
    grib_names=("tp",), to_display=to_mm, step_delta=-PRECIP_WINDOW_HOURS,
    units="mm", label=f"累积降水（前 {PRECIP_WINDOW_HOURS}h 基准时效）"))

register_field(FieldSpec(
    name="tp_interval", requires=("tp", "tp_t0"),
    derive=precipitation_amount, units="mm",
    label=f"最近 {PRECIP_WINDOW_HOURS} 小时降水量"))

register_field(FieldSpec(
    name="tprate", requires=("tp_interval",),
    derive=precipitation_rate(PRECIP_WINDOW_HOURS), units="mm/h",
    label=f"小时雨强（最近 {PRECIP_WINDOW_HOURS}h 平均）"))


# ---------------------------------------------------------------- 降雪与积雪（水当量口径，与 tp 同为起报累积）
register_field(FieldSpec(
    name="sf", prefix="sf", param="sf", levtype="sfc",
    grib_names=("sf",), to_display=to_mm, units="mm",
    label="累积降雪（水当量）"))

register_field(FieldSpec(
    name="sd", prefix="sd", param="sd", levtype="sfc",
    grib_names=("sd",), to_display=to_mm, units="mm",
    label="积雪深度（水当量）"))

register_field(FieldSpec(
    name="sf_t0", prefix="sf", param="sf", levtype="sfc",
    grib_names=("sf",), to_display=to_mm, step_delta=-PRECIP_WINDOW_HOURS,
    units="mm", label=f"累积降雪（前 {PRECIP_WINDOW_HOURS}h 基准时效）"))

register_field(FieldSpec(
    name="sf_interval", requires=("sf", "sf_t0"),
    derive=accumulation_difference("sf", "sf_t0"), units="mm",
    label=f"最近 {PRECIP_WINDOW_HOURS} 小时降雪量"))


# ---------------------------------------------------------------- 气压层
def _register_pressure_levels():
    """gh / t / u / v / q / r 按层次展开，避免为每个层次复制六段相同的注册代码。"""
    templates = {
        "gh": (to_dagpm, "dagpm", "位势高度"),
        "t": (to_celsius, "°C", "温度"),
        "u": (None, "m/s", "U 风"),
        "v": (None, "m/s", "V 风"),
        "q": (to_g_per_kg, "g/kg", "比湿"),
        "r": (to_percent, "%", "相对湿度"),
    }
    for level in PL_LEVELS:
        for param, (convert, units, label) in templates.items():
            register_field(FieldSpec(
                name=f"{param}{level}", prefix=f"{param}{level}",
                param=param, levtype="pl", levelist=level,
                grib_names=(param,), to_display=convert,
                units=units, label=f"{level} hPa {label}"))


_register_pressure_levels()


# ---------------------------------------------------------------- 气压层风速（官方只给 u/v，风速现场合成）
for _level in PL_LEVELS:
    register_field(FieldSpec(
        name=f"wspd{_level}", requires=(f"u{_level}", f"v{_level}"),
        derive=wind_speed(f"u{_level}", f"v{_level}"),
        units="m/s", label=f"{_level} hPa 风速（由 u/v 合成）"))


# ---------------------------------------------------------------- 水汽通量：q·V/g，暴雨分析标准量
# 单分量通量（qu/qv）既供水汽风羽画矢量，也是模长 qflux 的依赖；
# q 已换算成 g/kg，F = q·V/g 数值上即惯用的 g/(cm·hPa·s)。
for _level in PL_LEVELS:
    register_field(FieldSpec(
        name=f"qu{_level}", requires=(f"q{_level}", f"u{_level}"),
        derive=vapour_flux_component(f"q{_level}", f"u{_level}"),
        units="g/(cm·hPa·s)", label=f"{_level} hPa 水汽通量纬向分量"))

    register_field(FieldSpec(
        name=f"qv{_level}", requires=(f"q{_level}", f"v{_level}"),
        derive=vapour_flux_component(f"q{_level}", f"v{_level}"),
        units="g/(cm·hPa·s)", label=f"{_level} hPa 水汽通量经向分量"))

    register_field(FieldSpec(
        name=f"qflux{_level}", requires=(f"qu{_level}", f"qv{_level}"),
        derive=magnitude(f"qu{_level}", f"qv{_level}"),
        units="g/(cm·hPa·s)", label=f"{_level} hPa 水汽通量模"))


# ---------------------------------------------------------------- 水汽通量散度：∇·F，辐合（负值）对应暴雨落区
# 850 / 700 hPa 是低层水汽辐合的标准层次；纯派生，不新增下载
for _level in (850, 700):
    register_field(FieldSpec(
        name=f"qdiv{_level}", requires=(f"qu{_level}", f"qv{_level}"),
        derive=flux_divergence(f"qu{_level}", f"qv{_level}"),
        units="1e-7 g/(cm²·hPa·s)",
        label=f"{_level} hPa 水汽通量散度"))


# ---------------------------------------------------------------- 变温（同一要素两个时效）
def _register_temperature_pair():
    """t850 的两条时效注册项只差 step_delta，用一份模板生成，避免复制粘贴漂移。"""
    for name, delta, label in (
        ("t850_t0", -24, "850 hPa 温度（前 24h 基准时效）"),
        ("t850_t1", 0, "850 hPa 温度（当前时效）"),
    ):
        register_field(FieldSpec(
            name=name, prefix="t850", param="t", levtype="pl", levelist=850,
            grib_names=("t",), to_display=to_celsius, step_delta=delta,
            units="°C", label=label))


_register_temperature_pair()

register_field(FieldSpec(
    name="dt850", requires=("t850_t1", "t850_t0"),
    derive=temperature_tendency, units="°C",
    label="850 hPa 24 小时变温"))


# ---------------------------------------------------------------- 0°C 层高度（冻结高度）
# 开放数据没有直接的冻结高度参数：用四个相邻气压层的温度/位势高度插值派生
register_field(FieldSpec(
    name="hzero",
    requires=("t925", "t850", "t700", "t500",
              "gh925", "gh850", "gh700", "gh500"),
    derive=freezing_level_height, units="m",
    label="0°C 层高度（冻结高度）"))


# ---------------------------------------------------------------- 强天气与对流诊断
# 2 米露点：暖湿输送与对流潜势经典量（开放数据直接提供 2d）
# cfgrib 实测变量名是 d2m（与 GFS 同款，eccodes 不用 EC 的 2d 短名）
register_field(FieldSpec(
    name="dpt", prefix="dpt", param="2d", levtype="sfc",
    grib_names=("2d", "d2m"), to_display=to_celsius,
    units="°C", label="2米露点"))

# 垂直速度：全气压层（GRIB 原始单位 Pa/s，负=上升）；剖面图的黑色等值线数据源
for _level in PL_LEVELS:
    register_field(FieldSpec(
        name=f"w{_level}", prefix=f"w{_level}", param="w", levtype="pl",
        levelist=_level, grib_names=("w",),
        units="Pa/s", label=f"{_level} hPa 垂直速度"))

# 0-6 km 深层风切变：V(500 hPa) − V(10 m)，深对流组织度关键参数
register_field(FieldSpec(
    name="shear06", requires=("u10", "v10", "u500", "v500"),
    derive=bulk_shear("u500", "v500", "u10", "v10"),
    units="m/s", label="0-6 km 深层风切变（V500−V10m）"))

# ---------------------------------------------------------------- 台风轨迹
# 开放数据的 tc 轨迹产品（BUFR，非格点场）：type=tf 等定制请求在 track.py，
# data_format="bufr" 由适配器分发到轨迹取数链；selector[0] 是轨迹流（enfo 集合）
register_field(FieldSpec(
    name="tc_track", prefix="tc", param="tc", levtype="sfc",
    data_format="bufr", selector=("enfo",),
    units="", label="热带气旋集合轨迹（BUFR）"))
