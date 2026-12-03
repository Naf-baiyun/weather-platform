# -*- coding: utf-8 -*-
"""单站确定性时序图：一个或多个确定性要素 × 多时效的折线（剖面）图。

与 render_ensemble（集合成员时序）同版式：固定标题（左上）、时间行（右上）；
区别是每条线是一个确定性要素，无成员细线与分位带。
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .render import build_title, _trim_uniform_margin
from .render_ensemble import time_line


def render_point_series(series_list, meta, out_png, dpi=150, figsize=(12, 6.5)):
    """series_list: [{label, units, steps, values}]，values 中 None 表示该时效缺测。

    meta 与地图出图同结构（init_date/init_hour/source_label/resol_label...）。
    """
    fig, ax = plt.subplots(figsize=figsize, dpi=dpi)
    fig.subplots_adjust(left=0.10, right=0.97, top=0.88, bottom=0.12)

    for series in series_list:
        steps = series["steps"]
        values = [np.nan if v is None else float(v) for v in series["values"]]
        ax.plot(steps, values, marker="o", markersize=3.5, linewidth=1.6,
                label=f"{series['label']}（{series['units']}）" if series["units"]
                else series["label"])

    ax.set_xlabel("预报时效（小时）", fontsize=10)
    units = sorted({s["units"] for s in series_list if s["units"]})
    ax.set_ylabel(units[0] if len(units) == 1 else "要素值（单位见图例）", fontsize=10)
    all_steps = sorted({s for series in series_list for s in series["steps"]})
    if len(all_steps) <= 24:          # 时效多时交给 matplotlib 自动抽稀刻度
        ax.set_xticks(all_steps)
    ax.tick_params(axis="both", labelsize=8)
    ax.grid(True, linestyle="--", alpha=0.3)
    ax.legend(loc="best", fontsize=9, framealpha=0.9)

    box = ax.get_position()
    y_top = min(box.y1 + 0.010, 0.985)
    title = "、".join(s["label"] for s in series_list)
    station = series_list[0]["station"]
    fig.text(box.x0, y_top, build_title(title, meta, f"{station}单站时序"),
             ha="left", va="bottom", fontsize=11, fontweight="bold", color="#1a1a1a")
    fig.text(box.x1, y_top, time_line(meta, all_steps),
             ha="right", va="bottom", fontsize=8.5, color="#333333")

    out_png = str(out_png)
    fig.savefig(out_png, bbox_inches="tight", pad_inches=0.02, dpi=dpi)
    plt.close(fig)
    _trim_uniform_margin(out_png, dpi, 0.08, 0.08)
    return out_png
