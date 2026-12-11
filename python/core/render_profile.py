# -*- coding: utf-8 -*-
"""单站确定性时序剖面图（plotType=point_series）：时间 × 气压层综合剖面。

版式对标业务综合廓线图：
    RH 填色（绿色系 + 右侧色标）+ 温度等值线（红，4°C 间隔，负值虚线）
    + 垂直速度等值线（黑，0.2 Pa/s 间隔，上升为虚线）+ 全层风羽。
与 render_series / render_ensemble 同约定：固定标题（左上）、Lat/Lon（右上）。
"""
import datetime as dt

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter, NullFormatter

from .render import build_title, _trim_uniform_margin
from .render_ensemble import time_line


def _interp_logp(grid, levels, factor=4):
    """沿 log-p 垂直方向加密剖面：原始层直接填色/画线呈阶梯状，
    在相邻层间按 log(p) 线性插出 factor-1 个过渡层，观感接近连续大气。

    levels 为气压（hPa，降序排列），grid 形状 (n_levels, n_steps)。
    返回 (加密数组, 升序气压坐标)；np.interp 要求 x 升序，先翻成 log(p) 升序。
    """
    src = np.log(np.asarray(levels, dtype=float))[::-1]  # 升序 log-p（200→1000）
    dst = np.linspace(src.min(), src.max(),
                      (len(levels) - 1) * factor + 1)
    out = np.empty((len(dst), grid.shape[1]))
    for j in range(grid.shape[1]):
        col = np.asarray(grid[:, j], dtype=float)[::-1]
        ok = ~np.isnan(col)
        if ok.sum() >= 2:
            out[:, j] = np.interp(dst, src[ok], col[ok])
        else:
            out[:, j] = np.nan
    return out, np.exp(dst)          # 升序气压（200→1000），与数组行对应


def _dynamic_levels(values, step):
    """按数据实际范围生成 step 间隔的等值线层；常数场兜底 ±step。"""
    lo = np.floor(np.nanmin(values) / step) * step
    hi = np.ceil(np.nanmax(values) / step) * step
    if lo == hi:
        lo, hi = lo - step, hi + step
    return np.arange(lo, hi + step / 2, step)


def render_profile(grids, levels, omega_levels, steps, meta, point, out_png,
                   dpi=150, figsize=(12, 6.8)):
    """grids: {var: (n_层, n_steps) 数组}，var ∈ r/t/u/v/w（已换算业务单位）。

    levels 气压降序（hPa，r/t/u/v 的层次）；omega_levels 为 w 的层次（可空，
    少于 3 层时垂直速度等值线不画）；steps 预报时效（小时）；缺测为 NaN。
    """
    rh, temp = grids["r"], grids["t"]
    u, v = grids["u"], grids["v"]
    wz = grids.get("w")
    rh_d, p_dense = _interp_logp(rh, levels)
    temp_d, _ = _interp_logp(temp, levels)
    wz_d = p_w = None
    if wz is not None and len(omega_levels) >= 3:
        wz_d, p_w = _interp_logp(wz, omega_levels)
    steps = np.asarray(steps, dtype=float)

    fig, ax = plt.subplots(figsize=figsize, dpi=dpi)
    fig.subplots_adjust(left=0.075, right=0.90, top=0.88, bottom=0.12)
    ax.set_yscale("log")
    ax.set_ylim(max(levels), min(levels))     # 1000 hPa 在底、高层在顶

    # ---- RH 填色（加密层）+ 右侧色标 ----
    rh_levels = np.arange(55, 101, 5)
    cf = ax.contourf(steps, p_dense, rh_d, levels=rh_levels,
                     cmap="Greens", extend="max", alpha=0.85)
    cbar = fig.colorbar(cf, ax=ax, pad=0.012, fraction=0.035,
                        ticks=(60, 70, 80, 90))
    cbar.set_label("RH（%）", fontsize=10)

    # ---- 温度等值线（红，4°C，负值虚线）----
    ct = ax.contour(steps, p_dense, temp_d, levels=_dynamic_levels(temp, 4),
                    colors="#cc2222", linewidths=0.8)
    if ct.levels.size:
        ax.clabel(ct, inline=True, fontsize=6.5, fmt="%.0f")

    # ---- 垂直速度等值线（黑，0.2 Pa/s，负=上升，虚线）----
    if wz_d is not None:
        cw = ax.contour(steps, p_w, wz_d, levels=_dynamic_levels(wz_d, 0.2),
                        colors="#333333", linewidths=0.7)
        if cw.levels.size:
            ax.clabel(cw, inline=True, fontsize=6, fmt="%.1f")

    # ---- 风羽（原始层，每层×每时效一支）----
    yy, xx = np.meshgrid(np.asarray(levels, dtype=float), steps, indexing="ij")
    ax.barbs(xx, yy, u, v, length=4.2, pivot="middle",
             barb_increments={"half": 2, "full": 4, "flag": 20})

    # ---- 坐标轴：x 为北京时间，y 为气压层 ----
    begin = (dt.datetime.combine(meta["init_date"], dt.time(int(meta["init_hour"])))
             + dt.timedelta(hours=8))
    ax.xaxis.set_major_formatter(FuncFormatter(
        lambda h, _: f"{begin + dt.timedelta(hours=float(h)):%m%d%H}"))
    ax.set_yticks(levels)
    ax.set_yticklabels([str(lv) for lv in levels], fontsize=9)
    ax.yaxis.set_minor_formatter(NullFormatter())   # log 轴 6×10² 之类的次刻度标签不画
    ax.yaxis.set_minor_locator(plt.NullLocator())
    ax.set_ylabel("气压（hPa）", fontsize=10)
    ax.set_xlabel("北京时", fontsize=10)
    ax.tick_params(axis="x", labelsize=8)
    ax.grid(True, linestyle=":", alpha=0.35, color="#888888")

    # ---- 标题：左上固定格式，右上 Lat/Lon（红）+ 起报时间行 ----
    box = ax.get_position()
    y_top = min(box.y1 + 0.010, 0.985)
    station = point.get("name", "")
    fig.text(box.x0, y_top, build_title("单点综合时序剖面图", meta, f"{station}单站"),
             ha="left", va="bottom", fontsize=11, fontweight="bold", color="#1a1a1a")
    fig.text(box.x1, y_top + 0.012,
             f"Lat:{float(point['lat']):.2f}  Lon:{float(point['lon']):.2f}",
             ha="right", va="bottom", fontsize=10, fontweight="bold", color="#cc2222")
    fig.text(box.x1, y_top - 0.002, time_line(meta, [int(steps[0]), int(steps[-1])]),
             ha="right", va="bottom", fontsize=8, color="#333333")

    out_png = str(out_png)
    fig.savefig(out_png, bbox_inches="tight", pad_inches=0.02, dpi=dpi)
    plt.close(fig)
    _trim_uniform_margin(out_png, dpi, 0.08, 0.08)
    return out_png
