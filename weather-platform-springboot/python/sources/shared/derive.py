# -*- coding: utf-8 -*-
"""跨数据源共用的派生字段公式：开放数据没给、但可由已下载要素严格计算的量。

只放公式，不碰取数、缓存和绘图；编排层保证依赖字段已按同一时次加载。
各源私有的派生计算（如 ECMWF 的降水差分）留在各自包里。
"""
import numpy as np

G0 = 9.80665    # 重力加速度（m/s²），水汽通量惯用口径的换算常数


def temperature_tendency(fields):
    """24 小时变温：当前时效温度 − 前 24 h 温度（输入均为 °C）。

    两个时效由编排层按 `FieldSpec.step_delta` 分别取数，并强制同一 init，
    所以这里只做逐格点相减，不涉及单位或时间换算。
    """
    return fields["t850_t1"] - fields["t850_t0"]


def wind_speed(u_name, v_name):
    """生成风速派生函数：sqrt(u² + v²)，单位 m/s。

    官方只给 u/v 分量、不给风速成品；用闭包绑定字段名，
    让 fields.py 能按层次循环注册 wspd10 / wspd850 / ...。
    """
    def _calc(fields):
        return np.sqrt(fields[u_name] ** 2 + fields[v_name] ** 2)
    return _calc


def vapour_flux_component(q_name, wind_name):
    """生成单分量水汽通量派生函数：F = q·V / g。

    q 已是 g/kg（fields.py 的 to_display 负责单位换算），V 取 m/s。
    按惯用口径 F = q·V/g（g/(cm·hPa·s)），是暴雨分析水汽通量图的标准量：
    q=12 g/kg、V=12 m/s 时 F≈14.7，与业务图表量级一致。
    """
    def _calc(fields):
        return fields[q_name] * fields[wind_name] / G0
    return _calc


def magnitude(x_name, y_name):
    """生成模长派生函数：sqrt(x² + y²)，用于水汽通量大小等。"""
    def _calc(fields):
        return np.sqrt(fields[x_name] ** 2 + fields[y_name] ** 2)
    return _calc


EARTH_RADIUS = 6.371e6    # 地球半径（m），球面经纬网格差分用
DIV_SCALE = 1e5           # 每米散度 → 1e-7 g/(cm²·hPa·s) 业务量纲（×0.01 换厘米再 ×1e7）


def flux_divergence(fx_name, fy_name):
    """生成水汽通量散度派生函数：∇·F = [∂Fλ/∂λ + ∂(Fφ·cosφ)/∂φ] / (R·cosφ)。

    输入是 g/(cm·hPa·s) 口径的通量分量（qu/qv，fields.py 派生），
    在规则经纬网格上用 np.gradient 球面差分（纬度降序由坐标值自动处理）。
    结果换算成业务惯用的 1e-7 g/(cm²·hPa·s) 数值：辐合为负（蓝色）、辐散为正。
    """
    def _calc(fields):
        fx, fy = fields[fx_name], fields[fy_name]
        lat = np.deg2rad(np.asarray(fx["latitude"].values, dtype=float))
        lon = np.deg2rad(np.asarray(fx["longitude"].values, dtype=float))
        cos_phi = np.cos(lat)
        cos_grid = cos_phi[:, None]                       # (lat, 1)：按纬圈广播

        d_fx_dlon = np.gradient(fx.values, lon, axis=1)
        fy_cos = fy.values * cos_phi[:, None]
        d_fycos_dphi = np.gradient(fy_cos, lat, axis=0)
        div = (d_fx_dlon + d_fycos_dphi) / (EARTH_RADIUS * cos_grid)
        return fx.copy(data=div * DIV_SCALE)
    return _calc


def precip_type(fields):
    """GFS 四个相态 0/1 标识 → 相态码：0 无降水 / 1 雨 / 2 冻雨 / 3 冰粒 / 4 雪。

    同时为 1 时按 雪 > 冰粒 > 冻雨 > 雨 的顺序覆盖（循环顺序即优先级），
    与常规业务判读一致；缺测按无降水处理。
    """
    base = fields["crain"]
    out = np.zeros(np.asarray(base.values, dtype=float).shape)
    for name, code in (("crain", 1), ("cfrzr", 2), ("cicep", 3), ("csnow", 4)):
        flag = np.nan_to_num(np.asarray(fields[name].values, dtype=float)) > 0.5
        out[flag] = code
    return base.copy(data=out)
