# -*- coding: utf-8 -*-
"""底图数据预热：下载 10m 高精度 NaturalEarth 边界 + DataV 地级市边界。

跑一次即可完全离线出图（国界/省界/海岸线走 10m，市级边界走本地 GeoJSON 缓存）。
用法：python scripts/fetch_basemap.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.bootstrap  # noqa: F401  统一 UTF-8 输出

import cartopy
from cartopy.io import shapereader

# 出图代码实际用到的三类边界（见 core/basemap.py），全部取最高精度 10m
NE_PRODUCTS = (
    ("physical", "coastline"),                              # 海岸线
    ("cultural", "admin_0_boundary_lines_land"),            # 国界
    ("cultural", "admin_1_states_provinces_lines"),         # 省界
)


def fetch_natural_earth():
    root = Path(cartopy.config.get("data_dir", "")) / "shapefiles" / "natural_earth"
    print(f"==> NaturalEarth 缓存目录：{root}")
    ok = True
    for category, name in NE_PRODUCTS:
        label = f"ne_10m_{name}"
        print(f"==> 下载 {label}（首次几 MB~几十 MB，已存在则跳过）...")
        try:
            path = shapereader.natural_earth(resolution="10m", category=category, name=name)
        except Exception as e:
            print(f"[error] {label} 下载失败：{type(e).__name__}: {e}")
            ok = False
            continue
        path = Path(path)
        if path.suffix != ".shp":  # 返回的是 .shp 之外的成员时按同名 .shp 校验
            path = path.with_suffix(".shp")
        if path.exists():
            print(f"[ok] {label} -> {path}")
        else:
            print(f"[error] {label} 下载后未找到 .shp：{path}")
            ok = False
    return ok


def fetch_city_boundaries():
    from core.boundaries import CITY_SOURCES, load_cities
    print(f"==> DataV 市级边界缓存目录：{CITY_SOURCES.keys()} -> "
          f"{Path(__file__).resolve().parents[1] / 'data' / 'boundaries'}")
    ok = True
    for code in sorted(CITY_SOURCES):
        try:
            payload = load_cities(code)
            print(f"[ok] 市级边界 {code}：{len(payload['features'])} 个市")
        except Exception as e:
            print(f"[error] 市级边界 {code} 下载失败：{type(e).__name__}: {e}")
            ok = False
    return ok


def main():
    ok_ne = fetch_natural_earth()
    ok_city = fetch_city_boundaries()
    print()
    if ok_ne and ok_city:
        print("==> 全部底图数据就绪，出图将自动使用 10m 精度（无需任何参数）")
    else:
        print("==> 部分数据下载失败，请检查网络后重跑本脚本")
        sys.exit(2)


if __name__ == "__main__":
    main()
