# -*- coding: utf-8 -*-
"""GFS 字段目录：selector 是 `.idx` 里的 (变量名, 层次, 时效描述子串)。

与 ECMWF 的关键差别写在 describe_extra 里：GFS 的 APCP 是**时段累积量**
（`0-1 day acc` / `18-24 hour acc`），不是从起报累积，所以没有「差分出 3h 降水」
这一步，两个累积时段直接当两个字段注册。
"""
from core.spec import FieldSpec, register_field
from sources.shared.derive import (flux_divergence, magnitude, precip_type,
                                   temperature_tendency,
                                   vapour_flux_component, wind_speed)

KELVIN_OFFSET = 273.15
PA_PER_HPA = 100.0
GP_PER_DAGPM = 10.0
G_PER_KG = 1000.0

PL_LEVELS = (925, 850, 700, 500, 200)    # 200 hPa 供高空急流产品使用

HOUR_FCST = "hour fcst"      # 匹配 "24 hour fcst"，不匹配 "18-24 hour ave fcst"
ANY_FCST = "fcst"            # 单消息变量的宽松匹配：同时命中 "hour fcst" / "acc fcst"


def to_celsius(da):
    return da - KELVIN_OFFSET


def to_hpa(da):
    return da / PA_PER_HPA


def to_dagpm(da):
    return da / GP_PER_DAGPM


def to_g_per_kg(da):
    return da * G_PER_KG


def _ground(name, var, level, fcst, names, convert, units, label):
    register_field(FieldSpec(
        name=name, param=var, selector=(var, level, fcst),
        grib_names=names, to_display=convert, units=units, label=label))


_ground("t2m", "TMP", "2 m above ground", HOUR_FCST,
        ("t2m", "2t", "tmp"), to_celsius, "°C", "2米温度")
_ground("msl", "PRMSL", "mean sea level", HOUR_FCST,
        ("msl", "prmsl"), to_hpa, "hPa", "海平面气压")
_ground("sp", "PRES", "surface", HOUR_FCST,
        ("sp", "pres"), to_hpa, "hPa", "地面气压")
_ground("u10", "UGRD", "10 m above ground", HOUR_FCST,
        ("u10", "10u", "ugrd"), None, "m/s", "10米 U 风")
_ground("v10", "VGRD", "10 m above ground", HOUR_FCST,
        ("v10", "10v", "vgrd"), None, "m/s", "10米 V 风")
_ground("cape", "CAPE", "surface", HOUR_FCST,
        ("cape",), None, "J/kg", "对流有效位能")
_ground("tp24", "APCP", "surface", "0-1 day acc fcst",
        ("tp", "apcp"), None, "mm", "24 小时累积降水")
_ground("tp6h", "APCP", "surface", "18-24 hour acc fcst",
        ("tp", "apcp"), None, "mm", "最近 6 小时降水")

# 阵风 / 整层可降水量：官方单消息成品量，selector 用宽松时效描述
_ground("gust", "GUST", "surface", ANY_FCST,
        ("gust",), None, "m/s", "10米阵风")
_ground("pwat", "PWAT", "entire atmosphere (considered as a single layer)",
        ANY_FCST, ("pwat",), None, "mm", "整层可降水量")

# 降水相态四个 0/1 标识（原始码值，不做单位换算）
_ground("crain", "CRAIN", "surface", ANY_FCST,
        ("crain",), None, "", "雨标识（0/1）")
_ground("cfrzr", "CFRZR", "surface", ANY_FCST,
        ("cfrzr",), None, "", "冻雨标识（0/1）")
_ground("cicep", "CICEP", "surface", ANY_FCST,
        ("cicep",), None, "", "冰粒标识（0/1）")
_ground("csnow", "CSNOW", "surface", ANY_FCST,
        ("csnow",), None, "", "雪标识（0/1）")

# 相态合成：四个标识 → 统一相态码（0 无 / 1 雨 / 2 冻雨 / 3 冰粒 / 4 雪）
register_field(FieldSpec(
    name="ptype", requires=("crain", "cfrzr", "cicep", "csnow"),
    derive=precip_type,
    units="", label="降水相态"))


def _pressure(name, var, level, names, convert, units, label):
    _ground(name, var, f"{level} mb", HOUR_FCST, names, convert, units, label)


for _level in PL_LEVELS:
    _pressure(f"gh{_level}", "HGT", _level, ("gh", "hgt"), to_dagpm,
              "dagpm", f"{_level} hPa 位势高度")
    _pressure(f"t{_level}", "TMP", _level, ("t", "tmp"), to_celsius,
              "°C", f"{_level} hPa 温度")
    _pressure(f"r{_level}", "RH", _level, ("r", "rh"), None, "%",
              f"{_level} hPa 相对湿度")
    _pressure(f"q{_level}", "SPFH", _level, ("q", "spfh"), to_g_per_kg,
              "g/kg", f"{_level} hPa 比湿")
    _pressure(f"u{_level}", "UGRD", _level, ("u", "ugrd"), None, "m/s",
              f"{_level} hPa U 风")
    _pressure(f"v{_level}", "VGRD", _level, ("v", "vgrd"), None, "m/s",
              f"{_level} hPa V 风")

# 10 米风速（官方只给 u/v，风速现场合成），共享 wind10 产品要用
register_field(FieldSpec(
    name="wspd10", requires=("u10", "v10"), derive=wind_speed("u10", "v10"),
    units="m/s", label="10米风速（由 u/v 合成）"))

# 各气压层风速（由 u/v 合成）：jet200 等产品的 wspd{层}_fill 图层要用
for _level in PL_LEVELS:
    register_field(FieldSpec(
        name=f"wspd{_level}", requires=(f"u{_level}", f"v{_level}"),
        derive=wind_speed(f"u{_level}", f"v{_level}"),
        units="m/s", label=f"{_level} hPa 风速（由 u/v 合成）"))


# ---------------------------------------------------------------- 水汽通量：q·V/g（与 ECMWF 同一公式与口径）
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


# ---------------------------------------------------------------- 水汽通量散度：与 ECMWF 同一派生公式与口径
for _level in (850, 700):
    register_field(FieldSpec(
        name=f"qdiv{_level}", requires=(f"qu{_level}", f"qv{_level}"),
        derive=flux_divergence(f"qu{_level}", f"qv{_level}"),
        units="1e-7 g/(cm²·hPa·s)",
        label=f"{_level} hPa 水汽通量散度"))


# ---------------------------------------------------------------- 变温（同一要素两个时效，与 ECMWF 同一派生公式）
register_field(FieldSpec(
    name="t850_t0", param="TMP", selector=("TMP", "850 mb", HOUR_FCST),
    grib_names=("t", "tmp"), to_display=to_celsius, step_delta=-24,
    units="°C", label="850 hPa 温度（前 24h 基准时效）"))

register_field(FieldSpec(
    name="t850_t1", param="TMP", selector=("TMP", "850 mb", HOUR_FCST),
    grib_names=("t", "tmp"), to_display=to_celsius,
    units="°C", label="850 hPa 温度（当前时效）"))

register_field(FieldSpec(
    name="dt850", requires=("t850_t1", "t850_t0"), derive=temperature_tendency,
    units="°C", label="850 hPa 24 小时变温"))
