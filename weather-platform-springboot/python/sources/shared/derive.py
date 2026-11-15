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
