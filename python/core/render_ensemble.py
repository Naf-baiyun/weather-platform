# -*- coding: utf-8 -*-
"""单站集合时序图：成员细线 + 分位带 + 中位数 + 确定性对比线。

不走地图渲染引擎：纯 matplotlib 时序图，无 cartopy/底图。版式沿用地图
出图的固定标题（左上）与时间行（右上）约定。
"""
import datetime as dt

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from . import station
from .render import build_title, _trim_uniform_margin


def time_line(meta, steps):
    """右上角时间行：起报（北京时）+ 预报时段 + 时效范围。"""
    init = dt.datetime.combine(meta["init_date"], dt.time(int(meta["init_hour"])))
    begin = init + dt.timedelta(hours=8)
    ends = [begin + dt.timedelta(hours=int(s)) for s in steps]
    return (f"起报时间：{begin:%Y-%m-%d %H}时（北京时）　"
            f"预报时间：{ends[0]:%m-%d %H}时 ~ {ends[-1]:%m-%d %H}时　"
            f"时效：+{steps[0]}~{steps[-1]}h")


def _interval_amounts(matrix):
    """tp 从起报累积 → 逐时效时段量：首帧为累积值，其后逐成员差分（负值截 0）。"""
    out = np.empty_like(matrix, dtype=float)
    out[:, 0] = np.maximum(matrix[:, 0], 0.0)
    out[:, 1:] = np.maximum(np.diff(matrix, axis=1), 0.0)
    return out


def render_ensemble(series, meta, out_png, dpi=150, figsize=(12, 6.5)):
    """series: station.EnsembleSeries；meta 与地图出图同结构。"""
    steps = list(series.steps)
    if len(steps) < 2:
        raise ValueError("集合时序图至少需要 2 个时效，请用 steps/stepRange 指定")
    matrix = station.member_matrix(series)
    if matrix.size == 0:
        raise ValueError("集合序列没有可用成员数据")
    is_precip = series.name == "ens_tp"
    if is_precip:
        matrix = _interval_amounts(matrix)
        if len(series.control) == len(steps):
            control = np.concatenate([[max(series.control[0], 0.0)],
                                      np.maximum(np.diff(series.control), 0.0)])
        else:
            control = ()
    else:
        control = series.control

    fig, ax = plt.subplots(figsize=figsize, dpi=dpi)
    fig.subplots_adjust(left=0.10, right=0.97, top=0.88, bottom=0.12)
    q10, q25, q50, q75, q90 = np.nanpercentile(
        matrix, [10, 25, 50, 75, 90], axis=0)

    for row in matrix:                       # 成员细线铺底
        ax.plot(steps, row, color="#b7b7b7", linewidth=0.6, alpha=0.35, zorder=1)
    ax.fill_between(steps, q10, q90, color="#9ecae1", alpha=0.45,
                    label="10–90% 分位", zorder=2)
    ax.fill_between(steps, q25, q75, color="#6baed6", alpha=0.55,
                    label="25–75% 分位", zorder=3)
    ax.plot(steps, q50, color="#1f4e79", linewidth=2.2,
            label="集合中位数", zorder=4)
    if len(control) == len(steps):
        ax.plot(steps, control, color="#c0392b", linewidth=1.8,
                linestyle="--", label="确定性预报（oper）", zorder=5)

    ax.set_xlabel("预报时效（小时）", fontsize=10)
    ylabel = ("时段降水（mm，逐时效差分）" if is_precip
              else f"{series.label}（{series.units}）")
    ax.set_ylabel(ylabel, fontsize=10)
    ax.set_xticks(steps)
    ax.tick_params(axis="both", labelsize=8)
    ax.grid(True, linestyle="--", alpha=0.3)
    ax.legend(loc="upper right", fontsize=8, framealpha=0.9)

    box = ax.get_position()
    y_top = min(box.y1 + 0.010, 0.985)
    fig.text(box.x0, y_top, build_title(series.label, meta, f"{series.station}单站集合"),
             ha="left", va="bottom", fontsize=11, fontweight="bold", color="#1a1a1a")
    fig.text(box.x1, y_top, time_line(meta, steps),
             ha="right", va="bottom", fontsize=8.5, color="#333333")

    out_png = str(out_png)
    fig.savefig(out_png, bbox_inches="tight", pad_inches=0.02, dpi=dpi)
    plt.close(fig)
    _trim_uniform_margin(out_png, dpi, 0.08, 0.08)
    return out_png
