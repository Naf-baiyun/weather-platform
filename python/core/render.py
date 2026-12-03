# -*- coding: utf-8 -*-
"""公共渲染引擎：按 zorder 依次绘制 LayerSpec，不含任何具体气象要素分支。

新增绘制类型只需在 _draw_layer 增加一个 kind 分支；新增要素只需注册新的 LayerSpec。
"""
import datetime as dt
import math
import os
import sys
from pathlib import Path

import cartopy.crs as ccrs
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager, patheffects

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
    """固定标题格式：<数据源> <精度> <产品中文名>　区域：<区域中文名>。

    数据源显示名与分辨率标签都由 meta 提供，公共层不认得任何一家模式；
    请求里的自定义 title 已停用（plot.py 忽略），图上永远用本格式。
    """
    return (f"{meta.get('source_label', meta['source'])} "
            f"{meta.get('resol_label', meta['resol'])} {product_title}　"
            f"区域：{area_name}")


def bjt_line(meta):
    """右上角时间标注（所有图都画）：起报/预报时间换算为北京时间（UTC+8）。"""
    init = dt.datetime.combine(meta["init_date"], dt.time(int(meta["init_hour"])))
    begin = init + dt.timedelta(hours=8)
    end = begin + dt.timedelta(hours=int(meta["step"]))
    return (f"起报时间：{begin:%Y-%m-%d %H}时（北京时）　"
            f"预报时间：{end:%Y-%m-%d %H}时　时效：+{meta['step']}h")


# 画布缩小一档：中国区 0.25° 数据 281 列格点，15 英寸宽是约 8px/格点，
# 插值距离过长填色面显软；12 英寸约 6.4px/格点，观感更紧实（对齐 TT 的
# 4~5px/格点量级）。需要更大输出时用 --figwidth 显式传参。
DEFAULT_FIGSIZE = (12.0, 11.5)
# 地图框宽高比兜底值：plot.py 已按区域经纬跨度自动推导（方形经纬度等比例，
# 中国区 70x40=1.75），此兜底仅覆盖未经推导的调用路径
DEFAULT_MAP_ASPECT = 1.75


def new_map(area, dpi=150, figsize=None, equal_aspect=False, map_aspect=None):
    """地图框按 map_aspect 铺满画布；equal_aspect=True 时恢复严格等比例。

    map_aspect 是地图框的「宽/高」：plot.py 缺省按区域经纬跨度自动推导
    （方形经纬度等比例，如中国区 70°x40°=1.75、东亚 51°x40°=1.275），
    保证不同区域都不被拉伸压扁；显式传参可覆盖，None 用 DEFAULT_MAP_ASPECT 兜底。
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
    数据格距不小于基准（0.25° 级粗网格）时窗口压到 2 点轻平滑：粗网格
    数据本身已经平滑过一次，再叠 0.75° 箱式平均会把等值线抹得更糊。
    """
    if x.size < 2 or y.size < 2:
        return size
    dx = float(abs(x[1] - x[0]))
    dy = float(abs(y[1] - y[0]))
    spacing = max(min(dx, dy), 1e-6)
    window = int(round(size * SMOOTH_REF_SPACING / spacing))
    if spacing >= SMOOTH_REF_SPACING:
        window = min(window, 2)     # 粗网格轻平滑（如 GFS 0.25°：3 点 → 2 点）
    return max(1, min(window, 15))  # 上限防大窗口拖慢出图


def _bilinear_zoom(values, factor):
    """双线性放大网格：每个格点插成 factor×factor 细格。"""
    h, w = values.shape
    padded = np.pad(values.astype(float), 1, mode="edge")
    out = np.empty((h * factor, w * factor), dtype=float)
    t = np.arange(factor) / factor
    for iy in range(h):
        for ix in range(w):
            block = padded[iy:iy + 2, ix:ix + 2]
            top = block[0, 0] + (block[0, 1] - block[0, 0]) * t
            bot = block[1, 0] + (block[1, 1] - block[1, 0]) * t
            for k in range(factor):
                wgt = t[k]
                out[iy * factor + k, ix * factor:ix * factor + factor] = \
                    top * (1 - wgt) + bot * wgt
    return out


def _smooth_cat_intensity(values, size, zoom, ncat):
    """相态×强度复合码专用平滑：相态众数、强度双线性，分开处理避免假色。

    复合码 = (相态-1)*ncat + 档位，0=无降水。相态是分类量（众数平滑 +
    最近邻放大），档位是连续量（双线性放大）；两者分开插值再组合，
    相态边界不会插值出中间相态的假色，强度梯度则平滑过渡。
    """
    v = np.asarray(values, dtype=np.int16)
    ptype = np.where(v > 0, (v - 1) // ncat + 1, 0).astype(np.int16)
    level = np.where(v > 0, (v - 1) % ncat + 1, 0).astype(float)
    ptype_s = _smooth_categories(ptype, size)
    ptype_f = np.repeat(np.repeat(ptype_s, zoom, axis=0), zoom, axis=1)
    level_f = np.clip(np.round(_bilinear_zoom(level, zoom)), 1, ncat).astype(np.int16)
    result = np.where(ptype_f > 0, (ptype_f - 1) * ncat + level_f, 0).astype(np.int16)
    # 相态众数平滑可能产生 0 与有效相态混合，clamp 防止越界成黑色
    return np.clip(result, 0, 4 * ncat).astype(np.int16)


def _smooth_categories(values, size):
    """分类码众数平滑：窗口内取出现最多的整数类别，消除离散填色的马赛克。

    只对 >0 的类别参与众数投票（0=无降水不参与，避免把边缘小雨抹成无降水），
    平票时保留中心格原值，保证不会凭空造出邻近相态。
    """
    if size <= 1:
        return values
    arr = np.asarray(values, dtype=np.int16)
    h, w = arr.shape
    padded = np.pad(arr, size // 2, mode="edge")
    # 展开每个窗口为 (H, W, size*size)，对 >0 的类别做逐窗口众数
    windows = np.lib.stride_tricks.sliding_window_view(padded, (size, size))
    flat = windows.reshape(h, w, size * size)
    out = np.zeros((h, w), dtype=np.int16)
    center = size // 2
    for iy in range(h):
        for ix in range(w):
            block = flat[iy, ix]
            vals = block[block > 0]
            if vals.size == 0:
                continue
            codes, counts = np.unique(vals, return_counts=True)
            top = codes[counts == counts.max()]
            c = arr[iy, ix]
            out[iy, ix] = c if c in top else top[0]
    return out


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
    步长会掉到 1，矢量符号互相压盖。这里按「相邻格点的屏幕距离」兜底，
    保证风羽/箭头中心间距不低于 target_pt（约 0.2 英寸）。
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


def _draw_quiver(ax, proj, layer, data, names):
    """风矢箭头：u/v 双字段，抽稀规则与风羽一致，避免高分辨率网格糊成一片。"""
    if len(names) != 2:
        raise ValueError(f"风矢箭头图层 {layer.name} 需要且只需要 u/v 两个字段，实际 {names}")
    u, v = data[names[0]], data[names[1]]
    ux, uy, u_values = _grid(u, layer.name)
    vx, vy, v_values = _grid(v, layer.name)
    if (u_values.shape != v_values.shape or ux.shape != vx.shape or uy.shape != vy.shape
            or not np.allclose(ux, vx) or not np.allclose(uy, vy)):
        raise ValueError(f"风矢箭头图层 {layer.name} 的 u/v 网格不一致，禁止错位叠图")

    if layer.stride:
        stride = layer.stride          # 显式步长优先，尊重手工调参
    else:
        stride = max(1, round(max(ux.size, uy.size) / max(1, layer.barb_density)))
        stride = max(stride, _screen_stride(ax, ux, uy))
    window = (slice(None, None, stride), slice(None, None, stride))
    u_plot, v_plot = u_values[window], v_values[window]
    if layer.quiver_unit:
        # 方向模式：矢量归一化成单位长度，所有箭头等长，只表输送方向；
        # 强度信息由同图的填色色标承担，箭头不再表达大小
        mag = np.sqrt(u_plot ** 2 + v_plot ** 2)
        safe = np.where(mag > 0, mag, 1.0)
        u_plot, v_plot = u_plot / safe, v_plot / safe
    print(f"[quiver] {layer.name}: {u_plot.size} 个箭头（stride={stride}）")
    options = dict(transform=proj, color=layer.colors or "#4a4a4a",
                   width=layer.quiver_width, alpha=layer.alpha, zorder=layer.zorder)
    if layer.quiver_scale is not None:
        options["scale"] = layer.quiver_scale
    return ax.quiver(ux[::stride], uy[::stride], u_plot, v_plot, **options)


def _draw_extrema(ax, proj, layer, data, names):
    """局部极值标注：阈值范围内的高/低压中心打 H/L，符号在上、数值在下。

    邻域内最大/最小才算中心，配合阈值只标显著系统；按强度排序后用最小间隔
    去重，既不漏掉次级中心，也不会密密麻麻。无白底，文字描边保证填色上可读。
    """
    x, y, v = _grid(data[names[0]], layer.name)
    radius = layer.extrema_radius
    if radius < 1:
        raise ValueError(f"极值图层 {layer.name} 的 extrema_radius 必须 >= 1")

    # 邻域极值：padding 后逐方向比较，中心等于窗口最大/最小即为候选中心
    pad = np.pad(v, radius, mode="edge")
    rows, cols = v.shape
    is_high = np.ones((rows, cols), dtype=bool)
    is_low = np.ones((rows, cols), dtype=bool)
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if dy == 0 and dx == 0:
                continue
            neighbor = pad[radius + dy:radius + dy + rows,
                           radius + dx:radius + dx + cols]
            is_high &= v >= neighbor
            is_low &= v <= neighbor

    candidates = []
    for kind, mask, threshold, want_max, color in (
            ("H", is_high, layer.extrema_max, True, layer.extrema_high_color),
            ("L", is_low, layer.extrema_min, False, layer.extrema_low_color)):
        ys, xs = np.where(mask & (v >= threshold if want_max else v <= threshold))
        for iy, ix in zip(ys, xs):
            candidates.append((float(v[iy, ix]), kind, int(iy), int(ix), color))
    # 按强度排序：H 从高到低、L 从低到高（统一用绝对值距离阈值的远近）
    candidates.sort(key=lambda c: (c[0] if c[1] == "H" else -c[0]), reverse=True)

    placed = []
    for value, kind, iy, ix, color in candidates:
        if any(k == kind and abs(iy - py) < layer.extrema_min_sep
               and abs(ix - px) < layer.extrema_min_sep
               for _, k, py, px, _ in placed):
            continue
        placed.append((value, kind, iy, ix, color))
        txt = ax.text(x[ix], y[iy], f"{kind}\n{value:.0f}",
                      transform=proj, ha="center", va="center",
                      fontsize=layer.extrema_fontsize, fontweight="bold",
                      linespacing=1.0, color=color, zorder=layer.zorder)
        txt.set_path_effects([
            patheffects.withStroke(linewidth=2.5, foreground="white")])
    for kind in ("H", "L"):
        k_n = [p for p in placed if p[1] == kind]
        vals = ",".join(f"{p[0]:.0f}" for p in k_n)
        print(f"[extrema] {layer.name} {kind}: {len(k_n)} 个中心 [{vals}]")
    return None


def _draw_values(ax, proj, layer, data, names):
    """网格数值标注（TT 格点图画法）：填色面上按格点逐行铺数值。

    stride=1 每个格点都标；0=自动抽稀——按每轴约 40 个数值取整步长，
    行列保持对齐。文字描白边，深浅色带上都可读；缺测格点跳过。
    """
    x, y, v = _grid(data[names[0]], layer.name)
    stride = layer.value_stride
    if stride < 0:
        raise ValueError(f"数值图层 {layer.name} 的 value_stride 必须 >= 0")
    if stride == 0:
        stride = max(1, math.ceil(max(x.size, y.size) / 40))
    color = layer.colors if isinstance(layer.colors, str) else "#1a1a1a"
    count = 0
    # 最外一圈不标：贴着图框边缘的数字被裁半个、观感差
    for iy in range(1, y.size - 1, stride):
        for ix in range(1, x.size - 1, stride):
            value = v[iy, ix]
            if not np.isfinite(value):
                continue
            count += 1
            txt = ax.text(x[ix], y[iy], layer.value_fmt % value,
                          transform=proj, ha="center", va="center",
                          fontsize=layer.fontsize, color=color,
                          zorder=layer.zorder)
            # 同色细描边模拟轻加粗：中文字体只有常规/两级粗细，fontweight
            # medium 会回落成常规；描边加粗量级更细且对任何字体都生效
            txt.set_path_effects([
                patheffects.withStroke(linewidth=0.7, foreground=color)])
    print(f"[values] {layer.name}: {count} 个格点数值（stride={stride}）")
    return None


def _track_xy(points, max_gap=6):
    """把轨迹点切成若干连续段：相邻点 tau 跳变超过 max_gap 小时即断开，
    避免把成员跳跃/缺报的断点连成横穿地图的长直线。
    返回 [(lons, lats), ...]，逐段绘制（不往坐标里塞 None/NaN，
    shapely 对 NaN 坐标会刷 RuntimeWarning）。"""
    segs, cur_lon, cur_lat, last_tau = [], [], [], None
    for p in points:
        if last_tau is not None and (p.tau - last_tau) > max_gap:
            segs.append((cur_lon, cur_lat))
            cur_lon, cur_lat = [], []
        cur_lon.append(p.lon)
        cur_lat.append(p.lat)
        last_tau = p.tau
    if cur_lon:
        segs.append((cur_lon, cur_lat))
    return segs


TC_WIND_LEVELS = (    # 中国台风等级（GB/T 19201，10m 最大风速下限 m/s）
    (17.2, "热带风暴", "#3b7dd8"),
    (24.5, "强热带风暴", "#f5c542"),
    (32.7, "台风", "#f28c28"),
    (41.5, "强台风", "#e4572e"),
    (51.0, "超强台风", "#c1121f"),
)
TC_TD_COLOR = "#8fc1e3"      # 热带低压（<17.2 m/s）
TC_MISS_COLOR = "#b5b5b5"    # 强度缺测


def _tc_level_color(wind):
    """按 10m 最大风速返回等级颜色；缺测灰色。"""
    if wind is None:
        return TC_MISS_COLOR
    if wind < TC_WIND_LEVELS[0][0]:
        return TC_TD_COLOR
    color = TC_WIND_LEVELS[0][2]
    for th, _, c in TC_WIND_LEVELS:
        if wind >= th:
            color = c
    return color


def _phoon_marker():
    """台风符号 marker：圆 + 右上/左下两条旋转弧臂（180° 对称）。

    matplotlib 把 Path marker 按外接框最长边缩放到 markersize，臂长收在
    圆半径 1.5 倍内让外接框接近方形，避免图标被压扁。
    """
    from matplotlib.path import Path
    circle = Path.circle((0, 0), 0.40)
    verts = [tuple(x) for x in circle.vertices]
    codes = list(circle.codes)
    for side in (1, -1):
        verts += [(0.00 * side, 0.40),                     # 起点：圆顶/圆底
                  (0.62 * side, 0.34), (0.55 * side, -0.02),   # 外缘甩出
                  (0.42 * side, -0.26), (0.10 * side, -0.36)]  # 内缘收回
        codes += [Path.MOVETO, Path.CURVE3, Path.CURVE3, Path.CURVE3, Path.CURVE3]
    return Path(verts, codes)


def _tc_colored_segments(points, max_gap=6):
    """轨迹点按时效断链 + 等级变色切分，返回 [(lons, lats, color), ...]。"""
    out, run_lon, run_lat, run_color, last_tau = [], [], [], None, None
    for p in points:
        color = _tc_level_color(p.wind)
        broken = last_tau is not None and (p.tau - last_tau) > max_gap
        if run_color is not None and (broken or color != run_color):
            out.append((run_lon, run_lat, run_color))
            run_lon, run_lat = [], []
        run_lon.append(p.lon)
        run_lat.append(p.lat)
        run_color = color
        last_tau = p.tau
    if run_lon:
        out.append((run_lon, run_lat, run_color))
    return out


def _tc_legend(ax):
    """等级图例：热带低压圆点 + 各等级台风图标。"""
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], marker="o", linestyle="none", markersize=5,
                      mfc="white", mec=TC_TD_COLOR, label="热带低压")]
    handles += [Line2D([], [], marker=_phoon_marker(), linestyle="none",
                       markersize=11, mfc=color, mec=color, label=name)
                for _, name, color in TC_WIND_LEVELS]
    ax.legend(handles=handles, loc="upper right", fontsize=7,
              framealpha=0.85, handletextpad=0.4, borderpad=0.4)


def _draw_tc_track(ax, proj, layer, collection):
    """台风轨迹：集合成员细线铺底 + 集合平均（或确定性）轨迹按强度着色，
    每 24h 标时效；强度达热带风暴（≥17.2 m/s）的点改画小型台风图标，
    等级颜色见图例。缺测强度的点为灰色。

    collection: spec.TrackCollection。
    """
    for storm in collection.storms:
        mean_pts = storm.mean_track()
        for member_no, points in storm.members:
            if not points:
                continue
            if mean_pts is None:        # 确定性轨迹：主线即唯一成员
                for lons, lats, color in _tc_colored_segments(points):
                    ax.plot(lons, lats, marker="o", markersize=3, color=color,
                            linewidth=1.8, alpha=0.9, transform=proj, zorder=8)
            else:                       # 集合成员：细线浅色铺底
                for lons, lats in _track_xy(points):
                    ax.plot(lons, lats, marker=".", markersize=2.5, color="#7fa8cc",
                            linewidth=0.6, alpha=0.35, transform=proj, zorder=7)
        # 时效标注画在均值（或唯一成员）轨迹上；颜色即强度，不再标气压数值
        ref = mean_pts or (storm.members[0][1] if storm.members else ())
        for p in ref:
            if p.tau % 24 == 0:
                color = _tc_level_color(p.wind)
                if p.wind is not None and p.wind >= TC_WIND_LEVELS[0][0]:
                    ax.plot(p.lon, p.lat, marker=_phoon_marker(), markersize=9,
                            mfc=color, mec=color, transform=proj, zorder=9)
                else:
                    ax.plot(p.lon, p.lat, marker="o", markersize=4.5, mfc="white",
                            mec=color, mew=1.2, transform=proj, zorder=9)
                ax.text(p.lon + 0.5, p.lat + 0.5, f"+{p.tau}", fontsize=6.5,
                        color="#1a1a1a", transform=proj, zorder=9)
        if mean_pts is not None:
            for lons, lats, color in _tc_colored_segments(mean_pts):
                ax.plot(lons, lats, color=color, linewidth=2.2,
                        transform=proj, zorder=8)
        if ref:
            start = ref[0]
            ax.text(start.lon - 1.2, start.lat - 1.2, storm.storm_id,
                    fontsize=8, fontweight="bold", color="#1a1a1a",
                    transform=proj, zorder=9)
        print(f"[track] {storm.storm_id}: "
              f"{len(storm.members)} 条成员轨迹（{collection.stream}）")
    _tc_legend(ax)
    return None


def _draw_layer(ax, proj, layer, data):
    """data: {字段名: 已换算单位的 DataArray}；单字段与多字段图层共用此入口。"""
    names = spec.layer_fields(layer)
    if layer.kind == "tc_track":
        return _draw_tc_track(ax, proj, layer, data[names[0]]), False
    if layer.kind == "barbs":
        return _draw_barbs(ax, proj, layer, data, names), False
    if layer.kind == "quiver":
        return _draw_quiver(ax, proj, layer, data, names), False
    if layer.kind == "extrema":
        return _draw_extrema(ax, proj, layer, data, names), False
    if layer.kind == "values":
        return _draw_values(ax, proj, layer, data, names), False
    if len(names) != 1:
        raise ValueError(f"图层 {layer.name} 的类型 {layer.kind} 只支持单字段，实际 {names}")

    x, y, v = _grid(data[names[0]], layer.name)
    if layer.kind == "contourf":
        norm_kwargs = {"norm": layer.norm} if layer.norm is not None else {}
        if isinstance(layer.norm, matplotlib.colors.BoundaryNorm):
            # 分类填色：分场平滑去马赛克。
            # cat_levels>0 = 复合码（相态×档位）：相态众数平滑、档位双线性插值，
            # 分开处理避免跨相态插值出假色；同时把网格放大 zoom 倍让格子变小。
            # 普通分类（如 ptype）：只做众数平滑。
            plot_v = v
            px, py = x, y
            if layer.smooth > 1:
                if layer.cat_levels > 0:
                    zoom = 4
                    plot_v = _smooth_cat_intensity(v, layer.smooth, zoom, layer.cat_levels)
                    px = np.interp(np.linspace(0, 1, x.size * zoom),
                                   np.linspace(0, 1, x.size), x)
                    py = np.interp(np.linspace(0, 1, y.size * zoom),
                                   np.linspace(0, 1, y.size), y)
                    px, py = np.meshgrid(px, py)
                else:
                    plot_v = _smooth_categories(v, layer.smooth)
            artist = ax.pcolormesh(px, py, plot_v, cmap=layer.cmap, norm=layer.norm,
                                   shading="auto", alpha=layer.alpha,
                                   edgecolors="none", zorder=layer.zorder,
                                   transform=proj)
            return artist, True
        artist = ax.contourf(x, y, v, levels=layer.levels, cmap=layer.cmap,
                             extend=layer.extend, alpha=layer.alpha,
                             # antialiased=False：关闭抗锯齿，消除相邻色带之间的
                             # 细缝（分档填色"一圈一圈"的边缘线）；档位边界与
                             # 分档读图语义保留，0.25°/0.1° 网格下边缘锯齿不可见
                             antialiased=False,
                             zorder=layer.zorder, transform=proj, **norm_kwargs)
        return artist, True
    if layer.kind == "contour":
        line_values = (_smooth(v, _effective_smooth(layer.smooth, x, y))
                       if layer.smooth > 1 else v)
        artist = ax.contour(x, y, line_values, levels=layer.levels, colors=layer.colors,
                            linewidths=layer.linewidths, linestyles=layer.linestyle,
                            alpha=layer.alpha, zorder=layer.zorder, transform=proj)
        return artist, False
    raise ValueError(f"未知图层类型 {layer.kind!r}；请在 core.render._draw_layer 扩展")


# 图四边白边宽度（英寸）：按实际墨迹裁剪（_trim_uniform_margin），
# 左右/上下分开可调——右侧有经纬度刻度文字时上下可单独收放
MARGIN_LR = 0.08
MARGIN_TB = 0.08


def _trim_uniform_margin(out_png, dpi, margin_lr=0.08, margin_tb=None):
    """按实际墨迹统一四边白边。

    savefig 的 bbox_inches=tight + pad 按各元素的**包围盒**计算，而文字
    包围盒自带字形留白（标题上方、刻度数字左侧各有几像素空白），四边的
    视觉留白因此不一。这里读回 PNG 找非白像素外接框，左右裁到 margin_lr、
    上下裁到 margin_tb（缺省与左右相同），保证白边视觉宽度可控且对称。
    """
    from PIL import Image
    if margin_tb is None:
        margin_tb = margin_lr
    img = Image.open(out_png).convert("RGB")
    arr = np.asarray(img)
    nonwhite = (arr < 245).any(axis=2)
    rows = np.where(nonwhite.any(axis=1))[0]
    cols = np.where(nonwhite.any(axis=0))[0]
    if not rows.size or not cols.size:
        return
    m_lr = max(1, round(margin_lr * dpi))
    m_tb = max(1, round(margin_tb * dpi))
    height, width = arr.shape[:2]
    box = (max(int(cols[0]) - m_lr, 0), max(int(rows[0]) - m_tb, 0),
           min(int(cols[-1]) + 1 + m_lr, width),
           min(int(rows[-1]) + 1 + m_tb, height))
    img.crop(box).save(out_png)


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
            cbar = fig.colorbar(artist, ax=ax, location="bottom",
                                pad=0.03, shrink=1.0, aspect=40)
            # 色标条与地图框同宽（含左右延伸箭头，箭头在色标 axes 内部），
            # 条厚按 aspect 反算保持细横条形态；不齐会左右超出版面
            abox = ax.get_position()
            cbox = cbar.ax.get_position()
            height = min(cbox.height, abox.width * fig.get_figwidth()
                         / (40.0 * fig.get_figheight()))
            # y 显式计算：贴着地图框下方（gap 只留经纬度刻度文字的行高），
            # 不用 make_axes 预留的大空隙，避免地图与色标之间一条空白带
            gap = 0.04
            cbar.ax.set_position([abox.x0, abox.y0 - gap - height,
                                  abox.width, height])
            # 刻度数字画在色标条上方（TT 版式），轴标签（单位）留在条下方
            cbar.ax.tick_params(axis="x", top=True, labeltop=True,
                                bottom=False, labelbottom=False)
            cbar.set_label(layer.colorbar_label, fontsize=9, labelpad=6)
            if layer.colorbar_ticks is not None:
                cbar.set_ticks(layer.colorbar_ticks)
                if len(layer.colorbar_ticks) > 30:
                    # 超密集刻度（>30 个）才斜排，避免横向挤成一团
                    cbar.ax.tick_params(axis="x", labelsize=6,
                                        labelrotation=60, pad=2)
                else:
                    cbar.ax.tick_params(labelsize=7)
            if layer.colorbar_ticklabels is not None:
                cbar.set_ticklabels([str(t) for t in layer.colorbar_ticklabels])
            if layer.colorbar_groups:
                # 复合色标（如相态×强度）：分组名标在刻度数字上方更高一行，
                # 数值刻度紧贴色标条，两组信息不重叠
                lo, hi = cbar.mappable.get_clim()
                span = hi - lo if hi > lo else 1.0
                for start, end, label in layer.colorbar_groups:
                    pos = ((start + end) / 2.0 - lo) / span
                    cbar.ax.text(pos, 1.42, label, transform=cbar.ax.transAxes,
                                 ha="center", va="bottom", fontsize=8,
                                 fontweight="bold")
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
    # 标题固定在地图左上角正上方、时间行固定在地图右上角正上方：以地图框
    # 边缘为锚（色标横条在图下方且与地图同宽，地图框即整张图的视觉边界），
    # 文字不出地图框左右边界、紧贴框顶
    abox = ax.get_position()
    y_top = min(abox.y1 + 0.004, 0.99)
    fig.text(abox.x0, y_top, title, ha="left", va="bottom",
             fontsize=11, fontweight="bold", color="#1a1a1a")
    fig.text(abox.x1, y_top, bjt_line(meta), ha="right", va="bottom",
             fontsize=8.5, color="#333333")
    if standard_map is not None:
        fig.text(0.995, 0.008, standard_map.caption, ha="right", va="bottom",
                 fontsize=7, color="#333333")
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    # pad 只给最小值；白边宽度统一由 _trim_uniform_margin 的 margin_in 控制
    # （英寸，按实际墨迹四边等宽裁剪，改白边调那个参数，不调这里的 pad）
    fig.savefig(out_png, bbox_inches="tight", pad_inches=0.02, dpi=dpi)
    plt.close(fig)
    _trim_uniform_margin(out_png, dpi, MARGIN_LR, MARGIN_TB)
    print(f"[ok] 已保存 {out_png}")
    return out_png
