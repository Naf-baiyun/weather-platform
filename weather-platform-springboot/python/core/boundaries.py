# -*- coding: utf-8 -*-
"""地级市行政边界：本地缓存优先，缺失时才下载公开行政区划 GeoJSON。

数据来源：阿里云 DataV 行政区划 `areas_v3/bound/<adcode>_full.json`。
缓存落在 python/data/boundaries/（已被 .gitignore 的 python/data/ 覆盖），
下载过一次后即可完全离线出图。

对外发布地图仍需换成有审图号的标准地图底图，与 NaturalEarth 说明一致。
"""
import json
from pathlib import Path

CACHE_DIR = Path(__file__).resolve().parents[1] / "data" / "boundaries"
CITY_SOURCES = {
    "440000": "https://geo.datav.aliyun.com/areas_v3/bound/440000_full.json",
}


def _download(url, target):
    """HTTPS 校验默认开启；只有显式设置 PLOT_INSECURE_TLS=1 才允许自签证书环境。

    以前网络异常会自动改成 verify=False 重试，等于把证书校验失败也当成
    「网络不好」，属于安全降级。现在把降级改成显式开关，便于审计。
    """
    import os
    import requests

    verify = os.environ.get("PLOT_INSECURE_TLS") != "1"
    response = requests.get(url, timeout=15, verify=verify)
    response.raise_for_status()
    payload = response.json()
    if not payload.get("features"):
        raise ValueError(f"行政区划数据没有 features：{url}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(f"[map] 市级边界已缓存 {target}（{len(payload['features'])} 个）")


def cache_path(code):
    return CACHE_DIR / f"{code}_full.json"


def load_cities(code):
    """返回 GeoJSON FeatureCollection；文件损坏或为空时自动重下。"""
    if code not in CITY_SOURCES:
        raise ValueError(f"未配置市级边界数据：{code}，可用：{sorted(CITY_SOURCES)}")
    path = cache_path(code)
    if not path.exists() or path.stat().st_size < 1024:
        _download(CITY_SOURCES[code], path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not payload.get("features"):
        raise ValueError(f"市级边界缓存为空：{path}")
    return payload


def add_city_boundaries(ax, code, labels=True):
    """画全部地级市边界，并在几何中心标纯深色市名（无白底 / 无描边）。"""
    import cartopy.crs as ccrs
    from shapely.geometry import shape

    features = load_cities(code)["features"]
    geometries, city_labels = [], []
    for feature in features:
        geometry = feature.get("geometry")
        if not geometry:
            continue
        geometries.append(shape(geometry))
        props = feature.get("properties", {})
        center = props.get("centroid") or props.get("center")
        # 去掉「市」后缀更清爽；深圳由 basemap 的星标统一标记，避免重复
        name = (props.get("name") or "").removesuffix("市")
        if labels and center and name and name != "深圳":
            city_labels.append((float(center[0]), float(center[1]), name))

    ax.add_geometries(geometries, crs=ccrs.PlateCarree(), facecolor="none",
                      edgecolor="#333333", linewidth=0.7, linestyle="-", zorder=7)
    # 纯黑加粗字（无白底/描边），层级略高于网格数值，避免被密集数字淹没
    for lon, lat, name in city_labels:
        ax.text(lon, lat, name, transform=ccrs.PlateCarree(),
                fontsize=6, fontweight="bold", color="#000000",
                ha="center", va="center", zorder=8.5)
    print(f"[map] 市级边界：{code}，{len(geometries)} 个市，{len(city_labels)} 个市名")
