# -*- coding: utf-8 -*-
"""绘图区域，name 用于中文标题；cities 指定要叠加的市级边界数据编码。

除预设区域外，Java 端可直接传 bbox 自定义绘图范围（见 parse_bbox / from_bbox）。
"""
import math

AREAS = {
    "china": dict(lon=(70, 140), lat=(15, 55), name="中国"),
    "south": dict(lon=(95, 140), lat=(5, 45), name="华南-西太平洋"),
    "guangdong": dict(lon=(109.4, 117.5), lat=(20.0, 25.7), name="广东省",
                      cities="440000"),   # 21 个地级市边界，见 core/boundaries.py
}

BBOX_ALIASES = {
    "lonMin": "lonMin", "lonmin": "lonMin", "lon_min": "lonMin", "west": "lonMin",
    "lonMax": "lonMax", "lonmax": "lonMax", "lon_max": "lonMax", "east": "lonMax",
    "latMin": "latMin", "latmin": "latMin", "lat_min": "latMin", "south": "latMin",
    "latMax": "latMax", "latmax": "latMax", "lat_max": "latMax", "north": "latMax",
}


def parse_bbox(value):
    """把 Java 传来的 bbox 归一成 (lonMin, latMin, lonMax, latMax)。

    接受：None、对象（camelCase / snake_case / west-south-east-north）、
    4 元数组 [west, south, east, north]、逗号分隔字符串 "w,s,e,n"。
    """
    if value is None or value == "":
        return None
    if isinstance(value, dict):
        keys = {}
        for key, val in value.items():
            canonical = BBOX_ALIASES.get(str(key))
            if canonical is None:
                raise ValueError(f"bbox 未知键 {key}，可用：lonMin/lonMax/latMin/latMax")
            keys[canonical] = val
        missing = [k for k in ("lonMin", "latMin", "lonMax", "latMax") if k not in keys]
        if missing:
            raise ValueError(f"bbox 缺少 {missing}")
        value = [keys["lonMin"], keys["latMin"], keys["lonMax"], keys["latMax"]]
    elif isinstance(value, str):
        value = [v.strip() for v in value.split(",")]
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise ValueError("bbox 需要 4 个数：lonMin,latMin,lonMax,latMax（或数组 [w,s,e,n]）")
    try:
        lon0, lat0, lon1, lat1 = (float(v) for v in value)
    except (TypeError, ValueError) as e:
        raise ValueError(f"bbox 必须是数值：{value}") from e
    if not all(math.isfinite(v) for v in (lon0, lat0, lon1, lat1)):
        raise ValueError(f"bbox 含非有限数值：{value}")
    if not (-180 <= lon0 < lon1 <= 360):
        raise ValueError(f"bbox 经度需 -180 <= lonMin < lonMax <= 360，收到 {lon0}~{lon1}")
    if not (-90 <= lat0 < lat1 <= 90):
        raise ValueError(f"bbox 纬度需 -90 <= latMin < latMax <= 90，收到 {lat0}~{lat1}")
    if lon1 - lon0 < 0.1 or lat1 - lat0 < 0.1:
        raise ValueError("bbox 范围过小（经纬跨度需 >= 0.1°）")
    return lon0, lat0, lon1, lat1


def from_bbox(bbox, base="china"):
    """用 bbox 覆盖预设区域的经纬度；name / cities 仍取自 base（如 guangdong 带市界）。"""
    if base not in AREAS:
        raise ValueError(f"未知基准区域 {base}，可用：{sorted(AREAS)}")
    lon0, lat0, lon1, lat1 = parse_bbox(bbox)
    area = dict(AREAS[base])
    area["lon"] = (lon0, lon1)
    area["lat"] = (lat0, lat1)
    area["name"] = f"自定义范围 {lon0:g}~{lon1:g}°E, {lat0:g}~{lat1:g}°N"
    area["bbox"] = (lon0, lat0, lon1, lat1)
    return area


def bbox_tag(bbox):
    """自定义范围在输出文件名里的短标识，避免同一区域不同 bbox 互相覆盖。"""
    lon0, lat0, lon1, lat1 = parse_bbox(bbox)
    return (f"lon{lon0:g}-{lon1:g}_lat{lat0:g}-{lat1:g}").replace(".", "p")


def bbox_dict(bbox):
    """回显给 Java 的标准 camelCase 对象。"""
    lon0, lat0, lon1, lat1 = parse_bbox(bbox)
    return {"lonMin": lon0, "latMin": lat0, "lonMax": lon1, "latMax": lat1}

