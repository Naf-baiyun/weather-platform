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


def bulk_shear(u_hi, v_hi, u_lo, v_lo):
    """生成深层风切变派生函数：上下两层风矢量差的大小（m/s）。

    0-6 km 体切变取 V(500 hPa) − V(10 m)（500 hPa 约 5.5~6 km），
    是深对流组织度（超级单体/飑线）的关键参数。
    """
    def _calc(fields):
        du = fields[u_hi] - fields[u_lo]
        dv = fields[v_hi] - fields[v_lo]
        return np.sqrt(du ** 2 + dv ** 2)
    return _calc


def accumulation_difference(cur_name, prev_name):
    """生成累积量差分派生函数：当前时效累积 − 前一时效累积（负值截 0）。

    「从起报累积到该时效」的量（EC tp/sf、GFS WEASD）做时段差分的通用公式；
    数值噪声或积雪消融可能产生极小负值，截断为 0。
    """
    def _calc(fields):
        return (fields[cur_name] - fields[prev_name]).clip(min=0.0)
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

# 0°C 层高度插值用的气压层（自下而上）与对应的位势高度字段（dagpm）；
# EC / GFS 两源注册的同名字段（t925…t500、gh925…gh500），插值公式跨源共用
FREEZING_T_LEVELS = ("t925", "t850", "t700", "t500")
FREEZING_Z_LEVELS = ("gh925", "gh850", "gh700", "gh500")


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


# 相态×强度复合分类的档位：6 小时平均雨强（mm/h），细分 12 档。
# 4 种相态（雨/冻雨/冰粒/雪）× 12 档 + 无降水 1 档 = 49 类。
PTYPE_RATE_EDGES = (0.1, 0.2, 0.5, 1, 2, 3, 4, 6, 8, 10, 15, 24)
PTYPE_RATE_LABELS = ("0.1", "0.2", "0.5", "1", "2", "3",
                     "4", "6", "8", "10", "15", "24")


def precip_type_rate(fields):
    """相态码 × 6h 平均雨强 → 单一复合分类码（GFS 专用）。

    编码 = (相态码-1) × 12 + 档位(1~12)；无降水 = 0，总类别 0~48（49 类）。
    输入 ptype（相态码）与 tp6h（6h 累积 mm），雨强 = tp6h / 6。
    档位 0（雨强 < 0.1）视为无降水；1~12 对应 PTYPE_RATE_EDGES 分档。
    """
    ptype = np.asarray(fields["ptype"].values, dtype=float)
    tp6h = np.asarray(fields["tp6h"].values, dtype=float)
    rate = np.nan_to_num(tp6h, nan=0.0) / 6.0
    bins = np.digitize(rate, PTYPE_RATE_EDGES)  # 0~12，0=雨强不足 0.1
    out = np.where((ptype > 0) & (bins > 0), (ptype - 1) * 12 + bins, 0)
    return fields["ptype"].copy(data=out)


def freezing_level_height(fields):
    """0°C 层高度（m）：相邻气压层之间温度过 0°C 线性插值。

    开放数据没有直接的冻结高度参数；用 t925/850/700/500 与对应 gh 插值派生。
    自下而上扫描 (925,850) / (850,700) / (700,500) 三组层间，取第一组
    「下暖（≥0°C）上冷（≤0°C）」的层间做线性插值（即最贴地的冻结层）；
    整柱都低于 0°C（冬季寒潮）时冻结层贴地，按 0 m 处理，避免整图空白；
    整柱都高于 0°C（深厚暖柱）时无解，保持 NaN，填色层自然留白。
    """
    temps = np.stack([np.asarray(fields[name].values, dtype=float)
                      for name in FREEZING_T_LEVELS])
    heights = np.stack([np.asarray(fields[name].values, dtype=float)
                        for name in FREEZING_Z_LEVELS]) * 10.0    # dagpm → m
    result = np.full(temps.shape[1:], np.nan)
    for i in range(len(FREEZING_T_LEVELS) - 1):
        t_lo, t_hi = temps[i], temps[i + 1]
        z_lo, z_hi = heights[i], heights[i + 1]
        span = t_hi - t_lo
        crossing = (t_lo >= 0) & (t_hi <= 0) & (span != 0) & np.isnan(result)
        frac = np.divide(-t_lo, span, out=np.zeros_like(span), where=span != 0)
        result = np.where(crossing, z_lo + (z_hi - z_lo) * frac, result)
    result = np.where(np.isnan(result) & (temps[0] < 0), 0.0, result)
    return fields[FREEZING_T_LEVELS[0]].copy(data=result)
