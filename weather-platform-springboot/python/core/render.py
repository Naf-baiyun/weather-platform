# -*- coding: utf-8 -*-
"""公共渲染引擎：按 zorder 依次绘制 LayerSpec，不含任何具体气象要素分支。

新增绘制类型只需在 _draw_layer 增加一个 kind 分支；新增要素只需注册新的 LayerSpec。
"""
import math
import os
import sys
from pathlib import Path

import cartopy.crs as ccrs
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager

from . import spec
from .basemap import add_basemap

_CJK_FONTS = ("Microsoft YaHei", "SimHei", "SimSun", "Noto Sans CJK SC",
              "Source Han Sans SC", "WenQuanYi Micro Hei")
_CJK_FONT_FILES = ("msyh.ttc", "msyhbd.ttc", "simhei.ttf", "simsun.ttc")


def _setup_cjk_font():
    """自动探测系统中文字体，避免中文标题变成方框。"""
    installed = {f.name for f in font_manager.fontManager.ttflist}
    for name in _CJK_FONTS:
        if name in installed:
            plt.rcParams["font.sans-serif"] = [name, "DejaVu Sans"]
            return name
    fonts_dir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    for filename in _CJK_FONT_FILES:
        path = fonts_dir / filename
        if path.exists():
            font_manager.fontManager.addfont(str(path))
            name = font_manager.FontProperties(fname=str(path)).get_name()
            plt.rcParams["font.sans-serif"] = [name, "DejaVu Sans"]
            return name
    print("[warn] 未找到中文字体，中文标题可能显示为方框", file=sys.stderr)
    return None


CJK_FONT = _setup_cjk_font()
plt.rcParams["axes.unicode_minus"] = False

def build_title(product_title, meta, area_name):
    """数据源显示名与分辨率标签都由 meta 提供，公共层不认得任何一家模式。"""
    d = meta["init_date"]
    return (f"{meta.get('source_label', meta['source'])} {product_title}预报\n"
            f"起报：{d.year}年{d.month:02d}月{d.day:02d}日 {meta['init_hour']:02d}时（UTC）　"
            f"时效：+{meta['step']}小时　区域：{area_name}　"
            f"格点：{meta.get('resol_label', meta['resol'])}")


DEFAULT_FIGSIZE = (15.0, 14.4)      # 正方形基础上再拉宽，输出略宽的横版图
DEFAULT_MAP_ASPECT = 1.45           # 地图框目标「宽/高」；1.75 为 PlateCarree 严格等比例


def new_map(area, dpi=150, figsize=None, equal_aspect=False, map_aspect=None):
    """地图框按 map_aspect 横向展开；equal_aspect=True 时恢复严格等比例。

    GeoAxes 默认强制 equal，会把地图宽高比锁死在经纬度跨度上（中国区
    70°x40° 即 1.75:1），画在偏方的画布里会大量留白。改为 auto + 固定
    box_aspect：让国界 / 投影在横向铺得更开，又不至于完全拉成横幅。
    map_aspect 是地图框的「宽/高」，越大越宽；1.75 等价于严格等比例。
    """
    proj = ccrs.PlateCarree()
    width, height = figsize or DEFAULT_FIGSIZE
    fig = plt.figure(figsize=(width, height), dpi=dpi)
    ax = plt.axes(projection=proj)
    ax.set_extent([area["lon"][0], area["lon"][1],
                   area["lat"][0], area["lat"][1]], crs=proj)
    if equal_aspect:
        ax.set_aspect("equal")
    else:
        ax.set_aspect("auto")
        ax.set_box_aspect(1.0 / (map_aspect or DEFAULT_MAP_ASPECT))
    return fig, ax, proj


SMOOTH_REF_SPACING = 0.25   # smooth 参数的基准格距（°）：0.25° 网格按定义值平滑


def _effective_smooth(size, x, y):
    """平滑窗口按物理尺度自适应：格距越密窗口越大，等值线平滑尺度与分辨率无关。

    smooth 定义在 0.25° 基准上（3 = 约 0.75° 物理窗口）；同一要素换 0.1°
    数据时窗口自动放大，否则 3 个点只平滑 0.2°，等压线会出现碎折痕。
    """
    if x.size < 2 or y.size < 2:
        return size
    dx = float(abs(x[1] - x[0]))
    dy = float(abs(y[1] - y[0]))
    spacing = max(min(dx, dy), 1e-6)
    window = max(size, int(round(size * SMOOTH_REF_SPACING / spacing)))
    if window % 2 == 0:
        window += 1
    return min(window, 15)     # 上限防大窗口拖慢出图


def _smooth(values, size):
    """boxcar 均值平滑：只用于等值线，减少 0.1° 数据上的碎闭合圈。"""
    if size <= 1:
        return values
    pad = size // 2
    padded = np.pad(values.astype(float), pad, mode="edge")
    out = np.zeros_like(values, dtype=float)
    for dy in range(size):
        for dx in range(size):
            out += padded[dy:dy + values.shape[0], dx:dx + values.shape[1]]
    return out / (size * size)


def _grid(da, layer_name):
    """取出二维 (lat, lon) 网格；字段若带多余维度直接报错，避免静默画错。"""
    values = np.asarray(da.values, dtype=float)
    if values.ndim != 2:
        raise ValueError(f"图层 {layer_name} 需要二维 (lat, lon) 数据，实际形状 {values.shape}")
    return da.longitude.values, da.latitude.values, values


def _screen_stride(ax, ux, uy, target_pt=14.0):
    """网格点在画布上的间距（pt）不足 target_pt 时，计算防压盖的最小步长。

    数量目标（barb_density）只对大区域有意义；小区域 + 高分辨率网格时
    步长会掉到 1，风羽互相压盖。这里按「相邻格点的屏幕距离」兜底，
    保证风羽中心间距不低于 target_pt（约 0.2 英寸）。
    """
    fig = ax.figure
    box = ax.get_position()
    width_in = box.width * fig.get_figwidth()
    height_in = box.height * fig.get_figheight()
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    if ux.size < 2 or uy.size < 2 or x1 <= x0 or y1 <= y0:
        return 1
    dx = float(ux[1] - ux[0])
    dy = float(uy[1] - uy[0])
    spacing_pt = max(width_in / (x1 - x0) * dx,
                     height_in / (y1 - y0) * dy) * 72.0
    if spacing_pt <= 0:
        return 1
    return max(1, math.ceil(target_pt / spacing_pt))


def _draw_barbs(ax, proj, layer, data, names):
    """风羽：u/v 双字段，按 barb_density 自动抽稀，避免 0.1° 网格糊成一片。"""
    if len(names) != 2:
        raise ValueError(f"风羽图层 {layer.name} 需要且只需要 u/v 两个字段，实际 {names}")
    u, v = data[names[0]], data[names[1]]
    ux, uy, u_values = _grid(u, layer.name)
    vx, vy, v_values = _grid(v, layer.name)
    if (u_values.shape != v_values.shape or ux.shape != vx.shape or uy.shape != vy.shape
            or not np.allclose(ux, vx) or not np.allclose(uy, vy)):
        raise ValueError(f"风羽图层 {layer.name} 的 u/v 网格不一致，禁止错位叠图")

    if layer.stride:
        stride = layer.stride          # 显式步长优先，尊重手工调参
    else:
        stride = max(1, round(max(ux.size, uy.size) / max(1, layer.barb_density)))
        stride = max(stride, _screen_stride(ax, ux, uy))
    window = (slice(None, None, stride), slice(None, None, stride))
    print(f"[barbs] {layer.name}: {u_values[window].size} 个风羽（stride={stride}）")
    options = dict(transform=proj, length=layer.barb_length,
                   linewidths=layer.linewidths, alpha=layer.alpha, zorder=layer.zorder)
    if layer.colors:
        options["color"] = layer.colors
    if layer.barb_increments:
        options["barb_increments"] = layer.barb_increments
    return ax.barbs(ux[::stride], uy[::stride],
                    u_values[window], v_values[window], **options)


def _draw_layer(ax, proj, layer, data):
    """data: {字段名: 已换算单位的 DataArray}；单字段与多字段图层共用此入口。"""
    names = spec.layer_fields(layer)
    if layer.kind == "barbs":
        return _draw_barbs(ax, proj, layer, data, names), False
    if len(names) != 1:
        raise ValueError(f"图层 {layer.name} 的类型 {layer.kind} 只支持单字段，实际 {names}")

    x, y, v = _grid(data[names[0]], layer.name)
    if layer.kind == "contourf":
        norm_kwargs = {"norm": layer.norm} if layer.norm is not None else {}
        artist = ax.contourf(x, y, v, levels=layer.levels, cmap=layer.cmap,
                             extend=layer.extend, alpha=layer.alpha,
                             zorder=layer.zorder, transform=proj, **norm_kwargs)
        return artist, True
    if layer.kind == "contour":
        line_values = (_smooth(v, _effective_smooth(layer.smooth, x, y))
                       if layer.smooth > 1 else v)
        artist = ax.contour(x, y, line_values, levels=layer.levels, colors=layer.colors,
                            linewidths=layer.linewidths, linestyles=layer.linestyle,
                            alpha=layer.alpha, zorder=layer.zorder, transform=proj)
        return artist, False
    if layer.kind == "pcolormesh":
        norm = layer.norm
        if norm is None and layer.levels is not None:
            norm = matplotlib.colors.BoundaryNorm(layer.levels, len(layer.levels) - 1)
        artist = ax.pcolormesh(x, y, v, cmap=layer.cmap, norm=norm,
                               shading="auto", alpha=layer.alpha,
                               zorder=layer.zorder, transform=proj)
        return artist, True
    raise ValueError(f"未知图层类型 {layer.kind!r}；请在 core.render._draw_layer 扩展")


def render(layers, data, area, meta, out_png, title, basemap="10m",
           provinces=True, cities=True, dpi=150,
           figsize=None, equal_aspect=False, map_aspect=None,
           standard_map=None, strict=False):
    """layers: LayerSpec 列表；data: {字段名: 已换算单位的 DataArray}，图层按名取用。

    standard_map 传入 core.standard_map.StandardMap 时只画已审核边界，并在
    图右下角标注审图号；strict=True 时底图加载失败直接抛错，不产出残缺 PNG。
    """
    if not title:
        raise ValueError("render 需要非空标题（由 build_title 或请求 title 提供）")
    bars = [layer for layer in layers if layer.colorbar]
    if len(bars) > 1:
        raise ValueError("一张图只能有一个主色标，请检查产品配方或 --layers 组合")

    fig, ax, proj = new_map(area, dpi, figsize=figsize,
                            equal_aspect=equal_aspect, map_aspect=map_aspect)
    for layer in sorted(layers, key=lambda s: s.zorder):
        missing = [name for name in spec.layer_fields(layer) if name not in data]
        if missing:
            raise KeyError(f"图层 {layer.name} 缺少字段 {missing}")
        artist, has_bar = _draw_layer(ax, proj, layer, data)
        if layer.colorbar:
            if not has_bar:
                raise ValueError(f"图层 {layer.name} 的类型 {layer.kind} 不支持色标")
            cbar = fig.colorbar(artist, ax=ax, orientation="horizontal",
                                pad=0.06, shrink=0.7, aspect=40)
            cbar.set_label(layer.colorbar_label, fontsize=9)
            if layer.colorbar_ticks is not None:
                cbar.set_ticks(layer.colorbar_ticks)
                cbar.ax.tick_params(labelsize=7)
        if layer.kind == "contour" and layer.clabel:
            # 分段着色时数字自动跟随各自等值线颜色；clabel 的 colors 只接受单色
            line_color = layer.colors
            if isinstance(line_color, (list, tuple)) and len(line_color) == 1:
                line_color = line_color[0]
            clabel_kwargs = ({"colors": line_color}
                             if isinstance(line_color, str) else {})
            ax.clabel(artist, inline=True, fontsize=layer.fontsize,
                      fmt=layer.clabel_fmt, **clabel_kwargs)

    add_basemap(ax, preferred=basemap, provinces=provinces, area=area, cities=cities,
                standard_map=standard_map, strict=strict)
    ax.set_title(title, fontsize=11)
    if standard_map is not None:
        fig.text(0.995, 0.008, standard_map.caption, ha="right", va="bottom",
                 fontsize=7, color="#333333")
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, bbox_inches="tight", dpi=dpi)
    plt.close(fig)
    print(f"[ok] 已保存 {out_png}")
    return out_png
