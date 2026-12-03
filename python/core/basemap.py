# -*- coding: utf-8 -*-
"""底图：NaturalEarth 本地缓存按精度降级 + 省界 + 区域市界 + 标准地图接入。

对外发布时应该通过 `--standard-map` 换成制图方自备、带审图号的边界数据，
并开启 `--strict-basemap`：底图缺失一律报错，不允许「没有国界也算成功出图」。
"""
from pathlib import Path

import cartopy
import cartopy.crs as ccrs
import cartopy.feature as cfeature

from . import standard_map as sm

RESOLUTION_FALLBACK = ("50m", "110m")
PROVINCE_COLOR = "0.15"


def pick_resolution(category, name, preferred):
    """只用本地已有的 NaturalEarth 精度，避免绘图时联网下载卡住。"""
    root = Path(cartopy.config.get("data_dir", "")) / "shapefiles" / "natural_earth" / category
    for res in dict.fromkeys([preferred, *RESOLUTION_FALLBACK]):
        if (root / f"ne_{res}_{name}.shp").exists():
            return res
    return RESOLUTION_FALLBACK[-1]


def _attempt(label, action, strict):
    """内部出图允许降级，发布出图（strict）必须失败即停。"""
    try:
        return action()
    except Exception as e:
        if strict:
            raise RuntimeError(f"底图「{label}」加载失败，已阻止出图："
                               f"{type(e).__name__}: {e}") from e
        print(f"[warn] {label}跳过：{type(e).__name__}: {e}")
        return None


def add_provinces(ax):
    """只叠加我国省级行政界线，深灰实线；本地无图层时直接报错。"""
    from cartopy.io import shapereader
    root = Path(cartopy.config.get("data_dir", "")) / "shapefiles" / "natural_earth" / "cultural"
    shp = next((root / f"ne_{r}_admin_1_states_provinces_lines.shp"
                for r in ("10m", *RESOLUTION_FALLBACK)
                if (root / f"ne_{r}_admin_1_states_provinces_lines.shp").exists()), None)
    if shp is None:
        raise FileNotFoundError(f"本地无省级边界 shapefile：{root}")
    geoms = [rec.geometry for rec in shapereader.Reader(str(shp)).records()
             if rec.attributes.get("ADM0_A3") == "CHN"]
    ax.add_geometries(geoms, crs=ccrs.PlateCarree(), facecolor="none",
                      edgecolor=PROVINCE_COLOR, linewidth=0.65, linestyle="-", zorder=2)
    print(f"[map] 省界：{shp.name.split('_')[1]}，{len(geoms)} 条（中国）")


def _add_city_boundaries(ax, code):
    from .boundaries import add_city_boundaries
    add_city_boundaries(ax, code)


def add_basemap(ax, preferred="10m", provinces=True, area=None, cities=True,
                standard_map=None, strict=False):
    """绘制底图边界 + 经纬网 + 业务标注。

    standard_map 不为 None 时进入「标准地图模式」：只画清单里的已审核边界，
    明确跳过 NaturalEarth 国界/省界与 DataV 市界，避免审核边界被叠加污染。
    """
    if standard_map is not None:
        sm.draw(ax, standard_map)
        print("[map] 标准地图模式：跳过 NaturalEarth 国界/省界与 DataV 市界")
    else:
        coast_res = pick_resolution("physical", "coastline", preferred)
        border_res = pick_resolution("cultural", "admin_0_boundary_lines_land", preferred)
        print(f"[map] 海岸线={coast_res}，国界={border_res}")

        def coast():
            artist = ax.coastlines(resolution=coast_res, linewidth=0.7, color="black")
            artist.set_zorder(2)

        def borders():
            feature = cfeature.NaturalEarthFeature(
                "cultural", "admin_0_boundary_lines_land", border_res,
                facecolor="none", edgecolor="black")
            artist = ax.add_feature(feature, linewidth=0.8, linestyle="-")
            artist.set_zorder(2)

        _attempt("海岸线", coast, strict)
        _attempt("国界", borders, strict)
        if provinces:
            _attempt("省界", lambda: add_provinces(ax), strict)
        if cities and area and area.get("cities"):
            _attempt("市级边界", lambda: _add_city_boundaries(ax, area["cities"]), strict)

    tick_style = {"fontsize": 7, "color": "#888888"}   # 经纬度：灰色小字
    gl = ax.gridlines(draw_labels=True, dms=False, x_inline=False,
                      y_inline=False, linestyle="--", alpha=0.4,
                      xlabel_style=tick_style, ylabel_style=tick_style)
    gl.top_labels = False
    gl.left_labels = False
    gl.right_labels = False   # 纬度标签画进填色区（框内右缘），框外不画
    gl.bottom_labels = True
    _inside_lat_labels(ax, area)


def _inside_lat_labels(ax, area):
    """纬度刻度画在填色区内部右缘（黑框线左侧）：cartopy 的 gridline 标签
    只能落在框外，框内需按刻度值手工绘字；灰色小字、无底无描边。
    """
    import matplotlib.ticker as mticker

    if not area or not area.get("lat") or not area.get("lon"):
        return
    lat0, lat1 = sorted(float(v) for v in area["lat"])
    lons = area["lon"]
    locator = mticker.MaxNLocator(nbins=6, steps=[1, 2, 2.5, 5, 10])
    dx = (float(lons[1]) - float(lons[0])) * 0.012
    span = lat1 - lat0
    inset = span * 0.02        # 贴着框边的刻度不画（会被框线裁一半）
    for lat in locator.tick_values(lat0, lat1):
        if not lat0 + inset <= lat <= lat1 - inset:
            continue
        text = f"{abs(lat):g}°{'N' if lat >= 0 else 'S'}"
        ax.text(float(lons[1]) - dx, lat, text,
                transform=ccrs.PlateCarree(), ha="right", va="center",
                fontsize=7, color="#888888", zorder=10,
                clip_on=True)
