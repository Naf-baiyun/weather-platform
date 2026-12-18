# -*- coding: utf-8 -*-
"""数值预报绘图统一入口（供 Spring Boot ProcessBuilder 调用）。

    python plot.py --offline --product t2m --resol 0p1
    python plot.py --offline --elements t2m,wind10 --bbox 109.4,20,117.5,25.7
    python plot.py --request-file request.json      # Java 端推荐：一次传完整请求
    python plot.py --describe                       # 机器可读的能力清单
    python plot.py --capabilities                   # 精简能力快照（机构/精度/区域/产品），Java 启动时拉取
    python plot.py --list-products
    python plot.py --offline --all-products --resol 0p25 --init 2026111400
    python plot.py --offline --product t2m --steps 0,6,12,24 --gif   # 多时效批量 + GIF 动画

stdout 最后一行输出 PLOT_RESULT=<json>，Java 可直接解析 PNG 绝对路径；
批量模式同样是 PLOT_RESULT=<json>，只是多了 mode="batch" 与 results 数组。
"""
import argparse
import datetime as dt
import json
import math
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import core.bootstrap  # noqa: F401  必须最先导入：注入 eccodes DLL 路径
from core import areas, paths, settings, spec, station
from core import standard_map as sm
from core.render import DEFAULT_FIGSIZE, DEFAULT_MAP_ASPECT, build_title, render
from core.render_ensemble import render_ensemble
from core.render_profile import render_profile
from sources import registry

SOURCES = registry.SOURCE_NAMES
BASEMAPS = ("10m", "50m", "110m")

# Java 请求 JSON 允许出现的字段（camelCase 会自动转成 snake_case）
REQUEST_FIELDS = frozenset({
    "elements", "product", "layers", "products", "all_products", "step", "steps",
    "step_range", "gif", "gif_interval", "init",
    "bbox", "area", "resol", "source", "basemap", "dpi", "provinces", "cities",
    "basin", "mirror", "custom_config",
    "title", "offline", "refresh", "no_cache", "fig_width", "fig_height", "equal_aspect",
    "map_aspect", "standard_map", "strict_basemap",
    "point", "plot_type", "members",     # 单站集合预报（enfo）
    "show_values",                       # 填色图逐行格点数值标注
    "preview",                           # 预览出图：写到隔离目录，不改正式图
})


class _Parser(argparse.ArgumentParser):
    """参数错误抛 ValueError 走统一错误通道，而不是 argparse 默认的 usage 大段文本。"""

    def error(self, message):
        raise ValueError(f"命令行参数错误：{message}")


def build_parser():
    """只保留高频 CLI 参数；其余参数一律通过 --request JSON 传递（见 --describe 的 request.fields）。"""
    parser = _Parser(description="ECMWF/GFS 数值预报绘图")
    area_default = settings.runtime("area", "china")
    if area_default not in areas.AREAS:
        area_default = "china"
    parser.add_argument("--source", choices=SOURCES, default="ecmwf", help="数据源")
    parser.add_argument("--product", help="产品 ID（product.json 产品），见 --describe")
    parser.add_argument("--elements", help="要素 ID，逗号分隔；1~N 个，多个按顺序叠加")
    parser.add_argument("--request", help="完整请求 JSON 字符串")
    parser.add_argument("--request-file", help="完整请求 JSON 文件路径（UTF-8，推荐）")
    parser.add_argument("--describe", action="store_true",
                        help="输出机器可读的能力清单（产品/图层/要素/区域/请求字段）")
    parser.add_argument("--capabilities", action="store_true",
                        help="输出精简能力快照（数据源/分辨率/区域/产品/参数默认值），stdout 即纯压缩 JSON")
    parser.add_argument("--all-products", action="store_true",
                        help="批量出图：把 product.json 里本源全部产品各画一遍")
    parser.add_argument("--products", help="批量出图：逗号分隔的产品名（--all-products 的子集）")
    parser.add_argument("--save-settings", action="store_true",
                        help="保存配色/产品行为到 color.json / product.json（配 --request-file 传 patch）")
    parser.add_argument("--step", type=int, default=int(settings.runtime("step", 24)),
                        help="预报时效（小时）")
    parser.add_argument("--area", choices=areas.AREAS.keys(), default=area_default)
    return parser


def _snake(key):
    """Java 常用 camelCase，Python 内部用 snake_case。"""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", str(key)).lower()


def _as_bool(value, name):
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().lower() in ("true", "false", "1", "0"):
        return value.strip().lower() in ("true", "1")
    raise ValueError(f"请求字段 {name} 必须是布尔值，收到 {value!r}")


def _as_int(value, name, minimum=None):
    try:
        number = int(value)
    except (TypeError, ValueError) as e:
        raise ValueError(f"请求字段 {name} 必须是整数，收到 {value!r}") from e
    if minimum is not None and number < minimum:
        raise ValueError(f"请求字段 {name} 需 >= {minimum}，收到 {number}")
    return number


def normalize_request(payload):
    """校验并归一化 JSON 请求：未知字段直接报错，避免 Java 拼错参数却静默出图。"""
    if not isinstance(payload, dict):
        raise ValueError("请求 JSON 必须是对象")
    out = {}
    for key, value in payload.items():
        name = _snake(key)
        if name not in REQUEST_FIELDS:
            raise ValueError(f"未知请求字段 {key}，可用：{sorted(REQUEST_FIELDS)}")
        out[name] = value
    return out


def load_request(args):
    if args.request_file and args.request:
        raise ValueError("--request 与 --request-file 只能传一个")
    if args.request_file:
        text = Path(args.request_file).read_text(encoding="utf-8-sig")
    elif args.request:
        text = args.request
    else:
        return {}
    try:
        return normalize_request(json.loads(text.lstrip("\ufeff")))
    except json.JSONDecodeError:
        pass
    # JSON5 回退：请求文件允许 // 注释与尾逗号（与旧配置同款宽容度）
    try:
        import json5
    except ImportError:
        raise ValueError("请求 JSON 解析失败（严格 JSON）；安装 json5 后可支持注释写法")
    try:
        payload = json5.loads(text.lstrip("\ufeff"))
    except ValueError as e:
        raise ValueError(f"请求 JSON 解析失败：{e}")
    return normalize_request(payload)


def element_names(value):
    """把 elements / products 归一成字符串列表，用于结果回显与批量遍历。"""
    if not value:
        return []
    if isinstance(value, str):
        return [n.strip() for n in value.split(",") if n.strip()]
    if isinstance(value, (list, tuple)):
        return [str(n).strip() for n in value if str(n).strip()]
    raise ValueError(f"需要字符串或字符串数组，收到 {type(value).__name__}")


def parse_init(value):
    """把 YYYYMMDDHH 解析成 (date, hour)；None 表示按缓存/最新时次自动选择。"""
    if value is None or value == "":
        return None
    text = str(value).strip()
    try:
        stamp = dt.datetime.strptime(text, "%Y%m%d%H")
    except ValueError as e:
        raise ValueError(f"init 需为 YYYYMMDDHH（如 2026111400），收到 {text!r}") from e
    return stamp.date(), stamp.hour


def expand_steps(step=None, steps=None, step_range=None):
    """把 step / steps / stepRange 三种写法归一成升序去重的时效列表。"""
    if steps:
        return list(steps)
    if step_range:
        rng = step_range
        return list(range(rng["start"], rng["end"] + 1, rng["interval"]))
    return [step if step is not None else settings.runtime("step", 24)]


def auto_map_aspect(area):
    """按区域中心纬度校正的地面距离比推导地图框「宽/高」（PlateCarree）。

    经度 1° 的实际长度随 cos(纬度) 收缩；只按经纬度数比出图会把中高纬
    区域横向拉宽，省界/国界看起来扁。这里用区域中纬余弦校正，使地图框
    比例等于地面距离比；极端区域只做安全钳制，避免画布比例失控。
    """
    lon0, lon1 = area["lon"]
    lat0, lat1 = area["lat"]
    lat_mid = 0.5 * (lat0 + lat1)
    span_lon = max(abs(lon1 - lon0), 0.1)
    span_lat = max(abs(lat1 - lat0), 0.1)
    ratio = span_lon * math.cos(math.radians(lat_mid)) / span_lat
    return max(0.3, min(6.0, ratio))


def _cli_defaults():
    """已从 CLI 精简的参数在此补默认值（与旧版 --flag 默认一致）；请求 JSON 可覆盖。

    请求字段名与格式见 --describe 输出的 request.fields 段。
    """
    return {
        "layers": None, "bbox": None, "title": None,
        "steps": None, "step_range": None, "gif": False,
        "gif_interval": int(settings.runtime("gifInterval", 600)),
        "init": None, "resol": None,
        "basemap": settings.runtime("basemap", "10m"),
        "mirror": settings.runtime("mirror", "azure"),
        "standard_map": None, "strict_basemap": False,
        "dpi": int(settings.runtime("dpi", 150)),
        "fig_width": None, "fig_height": None,
        "equal_aspect": False, "map_aspect": None,
        "no_provinces": False, "no_cities": False,
        "offline": False, "refresh": False, "no_cache": False,
        "basin": settings.runtime("basin", "w"),
        "point": None, "plot_type": None, "members": None,
        # None=未显式指定：跟随产品的 showValues；请求可显式 true/false 覆盖
        "show_values": None,
        "preview": False,
    }


def build_request(argv=None):
    """CLI 参数打底，JSON 请求覆盖；返回统一的 SimpleNamespace 供主流程使用。"""
    raw = vars(build_parser().parse_args(argv)).copy()
    raw.update(_cli_defaults())
    payload = load_request(raw_to_args(raw))
    settings.apply_request_overrides(payload.get("custom_config"))
    raw.update(settings.runtime_overrides())
    for key in ("offline", "refresh", "no_cache", "equal_aspect", "strict_basemap",
                "all_products", "gif", "show_values", "preview"):
        if key in payload:
            payload[key] = _as_bool(payload[key], key)
    # 预览模式：出图写到隔离目录，避免覆盖正式图/污染时效小圈状态
    # 注意此处 raw 尚未 update payload（在 normalize 段之后），要读 payload
    paths.set_preview(bool(payload.get("preview", raw.get("preview"))))
    if "provinces" in payload:
        raw["no_provinces"] = not _as_bool(payload["provinces"], "provinces")
    if "cities" in payload:
        raw["no_cities"] = not _as_bool(payload["cities"], "cities")
    if "step" in payload:
        payload["step"] = _as_int(payload["step"], "step", minimum=0)
    if "steps" in payload and ("step" in payload or "step_range" in payload):
        raise ValueError("steps 与 step/stepRange 不能同时使用")
    if "step_range" in payload and "step" in payload:
        raise ValueError("stepRange 与 step 不能同时使用")
    if "steps" in payload and "step_range" in payload:
        raise ValueError("steps 与 stepRange 二选一")
    if "steps" in payload:
        values = payload["steps"]
        if isinstance(values, str):
            values = element_names(values)
        if not isinstance(values, (list, tuple)) or not values:
            raise ValueError("steps 需为非空小时数组，如 [0, 6, 12]")
        payload["steps"] = sorted({_as_int(v, "steps", minimum=0) for v in values})
        if len(payload["steps"]) > 500:
            raise ValueError("steps 数量上限 500，请分段请求")
    if "step_range" in payload:
        rng = payload["step_range"]
        if isinstance(rng, dict):
            if not {"start", "end"} <= set(rng):
                raise ValueError("stepRange 需含 start/end（可选 interval，默认 3）")
            start = _as_int(rng["start"], "stepRange.start", minimum=0)
            end = _as_int(rng["end"], "stepRange.end", minimum=0)
            interval = _as_int(rng.get("interval", 3), "stepRange.interval", minimum=1)
        elif isinstance(rng, (list, tuple)) and len(rng) in (2, 3):
            start = _as_int(rng[0], "stepRange", minimum=0)
            end = _as_int(rng[1], "stepRange", minimum=0)
            interval = (_as_int(rng[2], "stepRange.interval", minimum=1)
                        if len(rng) == 3 else 3)
        else:
            raise ValueError("stepRange 需为 {start,end,interval} 或 [start,end,interval]")
        if start > end:
            raise ValueError(f"stepRange.start({start}) 不能大于 end({end})")
        payload["step_range"] = {"start": start, "end": end, "interval": interval}
        if len(expand_steps(step_range=payload["step_range"])) > 500:
            raise ValueError("stepRange 展开后超过 500 个时效，请增大 interval 或缩小范围")
    if "gif_interval" in payload:
        payload["gif_interval"] = _as_int(payload["gif_interval"], "gif_interval",
                                          minimum=100)
    if "dpi" in payload:
        payload["dpi"] = _as_int(payload["dpi"], "dpi", minimum=50)
    for key in ("fig_width", "fig_height", "map_aspect"):
        # null 表示走默认/自动推导，不能丢进 float(None)
        if key in payload and payload[key] is not None:
            try:
                payload[key] = float(payload[key])
            except (TypeError, ValueError) as e:
                raise ValueError(f"请求字段 {key} 必须是数值") from e
    raw.update(payload)
    # ---- 单站集合模式（point 出现即激活）：与地图参数严格互斥 ----
    if payload.get("point") is not None:
        point = payload["point"]
        if not isinstance(point, dict) or not {"lat", "lon"} <= set(point):
            raise ValueError("point 需为 {\"lat\": 纬度, \"lon\": 经度, \"name\": 站名} 对象")
        try:
            lat, lon = float(point["lat"]), float(point["lon"])
        except (TypeError, ValueError) as e:
            raise ValueError("point.lat / point.lon 必须是数值") from e
        if not -90 <= lat <= 90 or not -180 <= lon <= 360:
            raise ValueError(f"point 经纬度超出范围：lat={lat}, lon={lon}")
        raw["point"] = {"lat": lat, "lon": lon,
                        "name": str(point.get("name") or f"{lat:.2f},{lon:.2f}")}
        plot_type = payload.get("plot_type") or "ensemble"
        if plot_type not in ("ensemble", "point_series"):
            raise ValueError(
                f"plot_type={plot_type!r} 暂不支持，仅 ensemble / point_series")
        raw["plot_type"] = plot_type
        conflicts = [k for k in ("area", "bbox", "product", "products",
                                 "all_products", "layers", "gif", "title")
                     if payload.get(k) is not None]
        if conflicts:
            raise ValueError(f"单站模式不接受 {conflicts}：单站图不走区域/产品菜单/GIF/自定义标题")
        if plot_type == "ensemble":
            elements = element_names(raw.get("elements")) or ["ens_t2m", "ens_tp"]
            bad = [e for e in elements if not e.startswith("ens_")]
            if bad:
                raise ValueError(f"集合模式只能选 ens_* 要素，收到 {bad}")
            raw["elements"] = elements
            if payload.get("members") is not None:
                members = _as_int(payload["members"], "members", minimum=2)
                if members > 50:
                    raise ValueError("members 上限 50（enfo 共 50 个扰动成员）")
                raw["members"] = members
            else:
                raw["members"] = 50
        else:
            # point_series：单站垂直时序剖面，固定要素组（RH/温度/垂直速度/风）
            # elements 不开放选择；层次取当前源 r/t/u/v 的公共层
            raw["elements"] = None
        if len(expand_steps(raw["step"], raw["steps"], raw["step_range"])) < 2:
            raise ValueError("单站集合图需要多个时效：请用 steps 或 stepRange 指定")
    if raw["no_cache"] and raw["offline"]:
        raise ValueError("--no-cache 与 --offline 互斥：离线模式无法绕过缓存")
    # CLI 来源的 steps/step-range 也归一成与 JSON 相同的结构
    if isinstance(raw["steps"], str):
        raw["steps"] = sorted({_as_int(v, "steps", minimum=0)
                               for v in element_names(raw["steps"])})
    if isinstance(raw["step_range"], (list, tuple)):
        rng = raw["step_range"]
        raw["step_range"] = {"start": rng[0], "end": rng[1],
                             "interval": rng[2] if len(rng) == 3 else 3}
    if raw["gif"] and len(expand_steps(raw["step"], raw["steps"],
                                       raw["step_range"])) < 2:
        raise ValueError("gif 动画需要至少 2 个时效：请通过 steps/stepRange 给多个值")
    for key in ("fig_width", "fig_height"):
        if raw[key] is not None and not 4 <= raw[key] <= 40:
            raise ValueError(f"{key} 需在 4~40 英寸之间，收到 {raw[key]}")
    if raw["map_aspect"] is not None and not 0.3 <= raw["map_aspect"] <= 6.0:
        raise ValueError(f"map_aspect 需在 0.3~6.0 之间，收到 {raw['map_aspect']}")

    raw["basin"] = str(raw["basin"] or "").lower().strip()
    if raw["basin"] and not re.fullmatch(r"[welpsa]+(,[welpsa]+)*|all", raw["basin"]):
        raise ValueError(f"basin={raw['basin']!r} 非法，可用 w/e/l/s/p/all，逗号分隔")
    for key, allowed in (("source", SOURCES), ("basemap", BASEMAPS),
                         ("area", areas.AREAS), ("mirror", ("azure", "aws", "ecmwf"))):
        if raw[key] not in allowed:
            raise ValueError(f"{key}={raw[key]!r} 非法，可用：{list(allowed)}")
    # resol 的合法集合由加载后的数据源适配器决定，见 main()
    if raw["dpi"] > 600:
        raise ValueError("dpi 上限 600")
    if raw["elements"] is not None and not element_names(raw["elements"]):
        raise ValueError("elements 至少需要 1 个要素 ID；用 --describe 查看可用要素")
    if raw["elements"] and (raw["layers"] or raw["product"]):
        raise ValueError("elements 与 product/layers 互斥，二选一")

    raw["products"] = element_names(raw.get("products"))
    raw["init"] = parse_init(raw.get("init"))
    if raw["all_products"] and raw["products"]:
        raise ValueError("--all-products 与 --products 二选一")
    if (raw["all_products"] or raw["products"]) and (
            raw["elements"] or raw["layers"] or raw["product"]):
        raise ValueError("批量出图不能与 elements / layers / product 同时使用")
    return SimpleNamespace(**raw)


def raw_to_args(raw):
    """load_request 只需要 request / request_file 两项。"""
    return SimpleNamespace(request=raw.get("request"),
                           request_file=raw.get("request_file"))


def describe(args, adapter):
    """Java 端启动时拉取；顶层字段保持旧契约，新增 sources 给出全源明细。"""
    extra = adapter.describe_extra()
    return {
        "request": {
            "transport": ["--request-file <UTF-8 JSON 文件>（推荐）", "--request <JSON 字符串>"],
            "fields": {
                "elements": {"type": "string[]", "required": True,
                             "desc": "要素 ID 列表，1~N 个；多个按顺序叠加。可用产品名/图层名/字段名，见 elements"},
                "product": {"type": "string", "desc": "单个产品名；与 elements / layers 互斥"},
                "layers": {"type": "string", "desc": "自由叠图的图层名，逗号分隔"},
                "products": {"type": "string[]", "desc": "批量出图的产品名列表；与 allProducts 二选一"},
                "allProducts": {"type": "bool", "default": False,
                                "desc": "批量出图：全部已注册产品各画一张"},
                "step": {"type": "int", "default": 24, "desc": "预报时效（小时），需 >= 元素的 minStep"},
                "steps": {"type": "int[]", "desc": "多时效批量：小时列表（如 [0,6,12]），一次进程按『要素/产品 × 时效』逐帧出图；与 step/stepRange 互斥"},
                "stepRange": {"type": "object|int[3]", "desc": "多时效批量：{start,end,interval} 或 [start,end,interval]，interval 默认 3"},
                "gif": {"type": "bool", "default": False,
                        "desc": "把多时效 PNG 帧拼成循环 GIF 动画（需至少 2 个可用时效，帧按 init 分组）"},
                "gifInterval": {"type": "int", "default": 600, "desc": "GIF 每帧停留毫秒，>=100"},
                "init": {"type": "string", "default": None,
                         "desc": "指定起报时次 YYYYMMDDHH；不传则由第一个字段锁定 / 自动回退"},
                "bbox": {"type": "object|number[4]", "desc": "自定义绘图范围；不传则用 area 预设"},
                "area": {"type": "string", "default": settings.runtime("area", "china"),
                         "desc": "预设区域；传 bbox 时它只提供 name/cities 等附加配置"},
                "customConfig": {"type": "object",
                                 "desc": "可选覆盖：{runtime,area:{name,cities},style:{layers:{图层名:{字段:值}}}}；"
                                         "优先级高于 config 配置"},
                "resol": {"type": "string", "default": adapter.default_resol,
                          "desc": f"该源可用分辨率：{list(adapter.resols)}"},
                "source": {"type": "string", "default": "ecmwf",
                           "desc": f"数据源，可用：{list(SOURCES)}；切换后要素清单随之变化"},
                "basemap": {"type": "string", "default": "10m"},
                "dpi": {"type": "int", "default": 150, "range": [50, 600]},
                "provinces": {"type": "bool", "default": True, "desc": "是否叠省界"},
                "cities": {"type": "bool", "default": True, "desc": "是否叠区域配置的市界/市名"},
                "title": {"type": "string", "desc": "已停用：标题固定为"
                          "\"<数据源> <精度> <产品中文名> 区域：<区域中文名>\"，传了也忽略"},
                "point": {"type": "object",
                          "desc": "单站集合预报：{\"lat\":22.54,\"lon\":114.06,\"name\":\"深圳\"}，"
                                  "出现即激活集合模式；与 area/bbox/product/gif 互斥"},
                "plotType": {"type": "string", "default": "ensemble",
                             "desc": "单站图类型：ensemble（50 成员集合时序图）| "
                                     "point_series（单站垂直时序剖面图，固定要素组）"},
                "members": {"type": "int", "default": 50, "range": [2, 50],
                            "desc": "集合成员数上限（enfo 共 50 个扰动成员），默认全量"},
                "offline": {"type": "bool", "default": False},
                "refresh": {"type": "bool", "default": False},
                "noCache": {"type": "bool", "default": False,
                            "desc": "完全跳过缓存读取（含起报时次探测），强制联网重新下载；"
                                    "与 offline 互斥"},
                "standardMap": {"type": "string", "default": None,
                                "desc": "标准地图清单 JSON 路径；启用后只画清单里的已审核边界并标注审图号"},
                "basin": {"type": "string", "default": "w",
                          "desc": "台风轨迹洋区过滤（仅 tc_track）：w/e/l/s/p，逗号分隔多选，all=不过滤；"
                                  "无匹配风暴时不出图，PLOT_RESULT 返回 status=no_active_tc/no_tc_in_basin"},
                "strictBasemap": {"type": "bool", "default": False,
                                  "desc": "底图加载失败直接退出码 2；启用 standardMap 时自动强制为 true"},
                "figWidth": {"type": "float", "default": DEFAULT_FIGSIZE[0], "range": [4, 40],
                             "desc": f"画布宽度（英寸）；默认 {DEFAULT_FIGSIZE[0]:g}"},
                "figHeight": {"type": "float", "default": DEFAULT_FIGSIZE[1], "range": [4, 40],
                              "desc": f"画布高度（英寸）；默认 {DEFAULT_FIGSIZE[1]:g}"},
                "equalAspect": {"type": "bool", "default": False,
                                "desc": "true=严格等比例地理形状；false=按 mapAspect 展开"},
                "mapAspect": {"type": "float", "default": None, "range": [0.3, 6.0],
                              "desc": "地图框宽高比；null/不传=按区域跨度 × cos(中纬) "
                                      "自动推导地面距离比，省界国界不变扁；显式传参覆盖"},
                "showValues": {"type": "bool", "default": False,
                               "desc": "true=在填色图上按格点逐行叠加数值标注（自动抽稀，"
                                       "无需手动添加 values 图层）；无填色层时跳过"},
            },
        },
        "activeSource": args.source,
        "sources": registry.describe_all(args.source),
        "resols": list(adapter.resols),
        "extra": extra,
        "basemaps": list(BASEMAPS),
        "areas": {key: {"lon": list(cfg["lon"]), "lat": list(cfg["lat"]),
                        "name": cfg["name"], "cities": cfg.get("cities")}
                  for key, cfg in areas.AREAS.items()},
        "config": settings.effective(),
        "bbox": {
            "object": {"lonMin": 0, "latMin": 0, "lonMax": 1, "latMax": 1},
            "array": "[lonMin, latMin, lonMax, latMax]",
            "lonRange": [-180, 360], "latRange": [-90, 90],
            "note": "东经按 0~360 表示（各源网格约定见 sources[*].extra.gribLongitude）",
        },
        "precip": extra.get("precip", {}),
        "standardMap": {
            "mode": "传入 standardMap 时只画清单中已审核边界，跳过 NaturalEarth / DataV 边界",
            "approvalNumber": "由制图方在清单里登记，出图右下角自动标注审图号",
            "strict": "清单缺失、边界文件缺失或读取失败一律退出码 2，不静默降级",
        },
        "elements": spec.element_catalog(),
        "products": product_details(),
        "layers": layer_details(),
        "stacking": {
            "rule": "一张图最多一个主填色层；等值线/风羽/风矢/极值标注可任意叠加",
            "fillKinds": list(spec.FILL_KINDS),
            "overlayKinds": ["contour", "barbs", "quiver", "extrema"],
            "ordering": "按 zorder 从小到大绘制；elements 数组顺序只决定字段加载顺序",
            "sameInit": "所有字段强制同一 init/step/resol，不同网格不自动 regrid",
        },
        "result": "stdout 最后一行 PLOT_RESULT=<json>，含 png / elements / bbox / extent 等；多时效为 mode=series（pngs/stepResults/gifs），批量模式为 mode=batch（results，逐产品含 pngs/gifs）",
        "exitCodes": {"0": "成功", "2": "业务错误（参数/缓存/取数/底图），stderr 以 [error] 开头"},
    }


def _capability_products():
    """当前激活源的产品能力清单：product.json 全部产品 + 图层派生的色标族。"""
    result = []
    for name, p in sorted(spec.PRODUCTS.items()):
        layers = [spec.LAYERS[l] for l in p.layers if l in spec.LAYERS]
        fill = next((l for l in layers if l.kind in spec.FILL_KINDS), None)
        entry = {
            "id": name,
            "title": p.title,
            "family": (fill.palette or None) if fill is not None else None,
            "minStep": spec.required_step(layers) if layers else 0,
            "layers": list(p.layers),
        }
        if p.elements:
            entry["elements"] = list(p.elements)
        result.append(entry)
    return result


def capabilities():
    """精简能力快照（--capabilities）：Java 启动时拉取，替代硬编码枚举。

    products 按三类出图形态分层：map（数值预报地图图）、ensemble（单站集合
    时序图）、point_series（单站垂直时序剖面图）。机构/精度/区域/产品全部以
    Python 端注册表与 product.json 为准，Java 与前端不得再静态枚举。
    """
    map_sources = []
    ensemble_sources = []
    series_sources = []
    sources_list = []
    for name in registry.SOURCE_NAMES:
        adapter = registry.load(name)
        sources_list.append({
            "id": name,
            "name": adapter.display_name,
            "resolutions": list(adapter.resols),
            "resolutionLabels": dict(adapter.resol_labels),
            "defaultResolution": adapter.default_resol,
            # 时效口径逐源自定，不统一（EC 与 GFS 的官方步长/上限不同）
            "defaultStep": adapter.default_step,
            "stepInterval": adapter.step_interval,
            "maxStep": adapter.max_step,
        })
        map_sources.append({"name": name, "items": _capability_products()})
        # 注意：element_catalog() 会跳过没有默认图层的字段，ens_* 集合要素
        # 恰属此类，必须直接从字段注册表取，否则集合清单恒为空。
        ensemble_sources.append({
            "name": name,
            "items": sorted(k for k in spec.FIELDS if k.startswith("ens_")),
        })
        series_sources.append({
            "name": name,
            "items": ["point_series"] if len(_profile_plan()[0]) >= 3 else [],
        })
    products = [
        {
            "type": "map",
            "label": "数值预报地图图",
            "trigger": "product | elements | layers（出现 point 时互斥）",
            "sources": map_sources,
        },
        {
            "type": "ensemble",
            "label": "单站集合时序图",
            "trigger": "point + plotType=ensemble（默认）",
            "note": "只能选 ens_* 集合要素；与 area/bbox/product/gif 互斥",
            "sources": ensemble_sources,
        },
        {
            "type": "point_series",
            "label": "单站垂直时序剖面图",
            "trigger": "point + plotType=point_series",
            "note": "固定要素组：RH 填色 + 温度/垂直速度等值线 + 全层风羽；"
                    "elements 不开放选择，层次取该源 r/t/u/v 公共层",
            "sources": series_sources,
        },
    ]
    return {
        "sources": sources_list,
        "areas": [{"id": key, "name": cfg["name"]} for key, cfg in areas.AREAS.items()],
        "products": products,
        "basemaps": list(BASEMAPS),
        "dpi": {"default": int(settings.runtime("dpi", 150)), "min": 50, "max": 600},
        "gifInterval": {"default": int(settings.runtime("gifInterval", 600)), "min": 100},
        "members": {"default": 50, "min": 2, "max": 50},
        "plotTypes": ["ensemble", "point_series"],
        "basins": ["w", "e", "l", "s", "p", "all"],
    }


def _with_grid_values(layers, values_cfg=None):
    """按唯一填色层派生 values 图层：复用 render._draw_values，不改渲染引擎。

    values_cfg 为产品级 values 配置（color/fmt/stride/fontsize），只作用于派生层；
    派发生在 apply_style 之前，派生层因此可被产品 styles 按图层名覆盖。
    """
    fills = [layer for layer in layers if layer.kind in spec.FILL_KINDS]
    if not fills:
        print("[warn] showValues: 无填色层，跳过数值标注")
        return layers
    fill = fills[0]   # validate_stack 已保证最多一个填色层
    if len(spec.layer_fields(fill)) != 1:
        raise ValueError(f"填色层 {fill.name} 不是单字段，无法自动加数值标注")
    field = spec.layer_fields(fill)[0]
    if any(layer.kind == "values" and spec.layer_fields(layer) == (field,)
           for layer in layers):
        return layers   # 产品已带同字段数值层，避免重复标注
    cfg = values_cfg or {}
    if not isinstance(cfg, dict):
        raise ValueError("product.values 必须是对象")
    return layers + [replace(
        fill, name=f"{fill.name}__values", kind="values", fields=(),
        colorbar=False, zorder=max(fill.zorder + 8, 10),
        colors=cfg.get("color", "#666666"),
        value_stride=cfg.get("stride", 0),
        value_fmt=cfg.get("fmt", "%.0f"),
        fontsize=cfg.get("fontsize", 5.5))]


def resolve_layers(args):
    """返回 (图层列表, 中文标题主体, 组合 ID)；产品、要素、自由组合都只是图层列表。

    风格只有一套：不管走预置产品还是自由叠图，图层观感（颜色/透明度/旗长）
    都以 LayerSpec 注册的原风格为准，出图方式不改变观感。
    产品出图传产品名，apply_style 据此叠加产品级配色覆盖。
    产品级 showValues/values 决定填色图是否逐行标数值；请求 showValues 可覆盖。
    """
    product_name = None
    product_cfg = None
    if getattr(args, "elements", None):
        layers, title, combo = spec.resolve_elements(args.elements)
    elif args.layers:
        names = [n.strip() for n in args.layers.split(",") if n.strip()]
        unknown = [n for n in names if n not in spec.LAYERS]
        if unknown:
            raise ValueError(f"未知图层 {unknown}，可用图层：{sorted(spec.LAYERS)}")
        layers = spec.validate_stack([spec.LAYERS[n] for n in names])
        fixed = spec.single_colorbar(layers)
        title = "与".join(layer.label or layer.name for layer in fixed)
        combo = "-".join(names)
    else:
        product_name = args.product or "t2m"
        if product_name not in spec.PRODUCTS:
            raise ValueError(f"未知产品 {product_name}，可用产品：{sorted(spec.PRODUCTS)}")
        product = spec.PRODUCTS[product_name]
        layers = spec.validate_stack([spec.LAYERS[n] for n in product.layers])
        title, combo = product.title, product_name
        product_cfg = settings.product(spec.active_source(), product_name) or {}

    # 先在原图层上派生 values 层，再统一 apply_style：
    # 这样派生层（xxx_fill__values）也能被产品 styles 按图层名覆盖颜色/字号。
    show_values = getattr(args, "show_values", None)
    if show_values is None:
        show_values = bool((product_cfg or {}).get("showValues", False))
    if show_values:
        layers = _with_grid_values(layers, (product_cfg or {}).get("values"))
    layers = [spec.apply_style(layer, product=product_name) for layer in layers]
    return layers, title, combo


def _jsonify(value):
    """numpy 数组 / tuple 转成 JSON 可序列化结构；None 原样返回。"""
    if value is None:
        return None
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (list, tuple)):
        return list(value)
    return value


def layer_details():
    """图层详情（--describe 的 layers 段）：配色编辑界面据此渲染。

    colors 为当前生效颜色（填色层=锚点/档位颜色数组；等值线/风羽=单色或分段数组）；
    levels 为只读刻度；editable=false 的填色层（内置色名色阶）不支持换色。
    colorFields 列出可编辑的颜色字段名：colors 或 extrema_high_color/low_color；
    extrema 层 colors=None，前端必须靠 colorFields 才知道要渲染两个色拾取器。
    """
    details = {}
    for name, layer in spec.LAYERS.items():
        fill = layer.kind in spec.FILL_KINDS
        if layer.kind == "extrema":
            color_fields = ["extrema_high_color", "extrema_low_color"]
        else:
            color_fields = ["colors"]
        details[name] = {
            "label": layer.label or name,
            "kind": layer.kind,
            "field": layer.field,
            "fields": list(layer.fields),
            "palette": layer.palette or None,
            "editable": (spec.cmap_rebuilder(name) is not None) if fill else True,
            "colors": _jsonify(layer.colors),
            "colorFields": color_fields,
            "extremaHighColor": getattr(layer, "extrema_high_color", None),
            "extremaLowColor": getattr(layer, "extrema_low_color", None),
            "levels": _jsonify(layer.levels),
            "colorbar": layer.colorbar,
            "minStep": spec.required_step([layer]),
        }
    return details


def product_details():
    """产品清单（--describe 的 products 段）：product.json 全部产品。"""
    out = {}
    for name, p in sorted(spec.PRODUCTS.items()):
        raw = settings.product(spec.active_source(), name) or {}
        entry = {"title": p.title, "layers": list(p.layers),
                 **({"elements": list(p.elements)} if p.elements else {}),
                 "styles": raw.get("styles") or {},
                 "showValues": bool(raw.get("showValues", False)),
                 "values": raw.get("values") or {},
                 }
        if "basin" in raw:
            entry["basin"] = raw["basin"]
        out[name] = entry
    return out


def save_settings(patch):
    """按 patch 保存颜色/产品行为到 color.json / product.json。

    patch: {"edits":[{"scope":"palette"|"layer"|"behavior", ...}], "resetIds":[...]}
    校验全部通过后才写；任一失败抛异常，整批不落盘。
    """
    from matplotlib.colors import is_color_like

    if not isinstance(patch, dict):
        raise ValueError("保存请求必须是对象")
    edits = patch.get("edits") or []
    if not isinstance(edits, list) or not edits:
        raise ValueError("edits 必须是非空数组")

    # 先全部校验并归类，绝不边校验边写
    palette_writes, layer_writes, behavior_writes = [], [], []
    for i, edit in enumerate(edits):
        if not isinstance(edit, dict):
            raise ValueError(f"edits[{i}] 必须是对象")
        scope = edit.get("scope")
        if scope == "palette":
            name = edit.get("name")
            colors = edit.get("colors")
            if not isinstance(name, str) or not name:
                raise ValueError(f"edits[{i}] 色板名非法")
            if not isinstance(colors, list) or not colors or not all(
                    isinstance(c, str) and is_color_like(c) for c in colors):
                raise ValueError(f"edits[{i}] 色板 {name} 颜色数组非法")
            expected = (COLOR_ANCHORS or {}).get(name)
            if expected and len(colors) != expected:
                raise ValueError(
                    f"色板 {name} 需要 {expected} 个颜色，收到 {len(colors)}")
            palette_writes.append((name, colors))
        elif scope == "layer":
            source, product_name = edit.get("source"), edit.get("product")
            layer_name, fields = edit.get("layer"), edit.get("fields")
            if not all(isinstance(x, str) and x for x in (source, product_name, layer_name)):
                raise ValueError(f"edits[{i}] layer 的 source/product/layer 必须非空")
            if not isinstance(fields, dict) or not fields:
                raise ValueError(f"edits[{i}] layer.fields 必须是非空对象")
            for key, value in fields.items():
                if key != "colors" and not key.endswith("_color"):
                    raise ValueError(f"edits[{i}] 只允许颜色字段，收到 {key}")
                values = value if isinstance(value, (list, tuple)) else (value,)
                if not all(isinstance(v, str) and is_color_like(v) for v in values):
                    raise ValueError(f"edits[{i}] 字段 {key} 含非法颜色 {value!r}")
            layer_writes.append((source, product_name, layer_name, fields))
        elif scope == "behavior":
            source, product_name = edit.get("source"), edit.get("product")
            field, value = edit.get("field"), edit.get("value")
            if not all(isinstance(x, str) and x for x in (source, product_name, field or "")):
                raise ValueError(f"edits[{i}] behavior 的 source/product/field 必须非空")
            if field not in ("showValues", "values", "basin"):
                raise ValueError(f"edits[{i}] 不支持的产品行为字段 {field}")
            behavior_writes.append((source, product_name, field, value))
        else:
            raise ValueError(f"edits[{i}] 未知 scope={scope!r}")

    for name, colors in palette_writes:
        settings.save_palette(name, colors)
    for source, product_name, layer_name, fields in layer_writes:
        settings.save_product_style(source, product_name, layer_name, fields)
    for source, product_name, field, value in behavior_writes:
        settings.save_product_behavior(source, product_name, field, value)
    return {"saved": len(edits)}


# 色板锚点数：从各源注册图层收集（palette → 锚点颜色数），用于保存时校验颜色数
COLOR_ANCHORS = {}


def _basin_set(raw):
    """洋区过滤集合：空/all 返回空集（不过滤），否则 {"W", ...}。"""
    if raw is None:
        return set()
    items = {p.strip().upper() for p in str(raw).split(",") if p.strip()}
    if not items or items == {"ALL"}:
        return set()
    return items


_CLIENT_CACHE = {}


def _client(args, adapter):
    """按 (数据源, 分辨率, 镜像) 复用取数客户端。

    EC 的 azure 镜像在构造 Client 时就会向 planetarycomputer 请求 SAS token，
    批量模式下逐产品新建客户端 = 逐产品一次 token 请求，会被限流（429，
    连全缓存的纯出图产品都失败）。一个进程一个客户端，token 在客户端内复用。
    """
    if args.offline:
        return None
    key = (args.source, args.resol, getattr(args, "mirror", None))
    if key not in _CLIENT_CACHE:
        _CLIENT_CACHE[key] = adapter.make_client(
            args.resol, getattr(args, "mirror", "azure"))
    return _CLIENT_CACHE[key]


def run_plot(args, adapter):
    """画一张图，返回结果字典；不负责打印 PLOT_RESULT，便于批量模式复用。"""
    layers, product_title, product_name = resolve_layers(args)
    custom_area_cfg = settings.area_overrides()
    bbox = areas.parse_bbox(getattr(args, "bbox", None))
    if bbox:
        area = areas.custom_area(bbox, custom_area_cfg, base=args.area)
    else:
        area = areas.override_area(areas.AREAS[args.area], custom_area_cfg)
    data_root = paths.data_dir(args.source)
    standard_map = sm.load_standard_map(args.standard_map) if args.standard_map else None
    strict = args.strict_basemap or standard_map is not None

    refresh = args.refresh or args.no_cache
    if args.offline and refresh:
        print("[warn] --offline 下忽略 --refresh，只用本地缓存")
        refresh = False
    client = _client(args, adapter)

    field_names = spec.fields_for_layers(layers)
    missing = [n for n in field_names if n not in spec.FIELDS]
    if missing:
        raise ValueError(f"未登记字段：{missing}")
    required_step = spec.required_step(layers)
    if args.step < required_step:
        raise ValueError(
            f"要素需要时效 step >= {required_step}h（见 --describe 的 minStep），"
            f"当前 step={args.step}")

    data, init = {}, args.init       # --init 指定时次时，从一开始就是 force_init
    for name in field_names:
        field = spec.FIELDS[name]
        if field.derive is not None:
            not_ready = [dep for dep in field.requires if dep not in data]
            if not_ready:
                raise ValueError(f"派生字段 {name} 缺少依赖 {not_ready}")
            data[name] = field.derive({dep: data[dep] for dep in field.requires})
            print(f"[derive] {name} <- {', '.join(field.requires)}")
            continue
        # 时段诊断量（变温 / 降水差分）需要同一要素的另一个时效；两时效强制同一 init
        field_step = args.step + field.step_delta
        if field_step < 0:
            raise ValueError(
                f"字段 {name} 需要时效 {field_step}h（--step {args.step} "
                f"{field.step_delta:+d}h），请增大 --step")
        value, this_init = adapter.load_field(
            field, field_step, args.resol, data_root, area,
            client=client, refresh=refresh, force_init=init)
        if init is None:
            init = this_init
        elif this_init != init:
            raise RuntimeError(
                f"字段 {name} 起报时次 {this_init} 与 {init} 不一致，禁止跨时次叠图")
        data[name] = value
    if init is None:
        raise RuntimeError("图层没有可取数的字段")

    # ---- 台风轨迹（BUFR，非格点场）：洋区过滤 + 轨迹驱动区域 + 状态契约 ----
    tc = next((v for v in data.values() if isinstance(v, spec.TrackCollection)), None)
    storm_ids = None
    if tc is not None:
        # 洋区过滤：产品级 basin（product.json）优先，其次请求/runtime 默认
        product_basin = None
        if product_name:
            product_basin = (settings.product(spec.active_source(), product_name) or {}).get("basin")
        basins = _basin_set(product_basin or getattr(args, "basin", "w"))
        storms = tc.storms
        if basins:
            storms = tuple(s for s in storms if s.storm_id[-1:].upper() in basins)
        if not storms:
            status = "no_active_tc" if not tc.storms else "no_tc_in_basin"
            ids = [s.storm_id for s in tc.storms]
            print(f"[track] 状态 {status}（{' '.join(ids) or '无风暴'}），不出图")
            return {"mode": "tc", "status": status, "storms": ids, "png": None,
                    "source": args.source, "sourceLabel": adapter.display_name,
                    "product": product_name, "init": None, "step": args.step,
                    "area": args.area, "areaTag": args.area}
        # 弱系统集合散布大、多个风暴同图会互相污染视野：一个风暴一张图，
        # 视野只由该风暴集合平均轨迹（预报共识路径）决定，外扩 5°；成员离群点
        # 不参与定视野，超出画布自动裁剪
        storm_ids = [s.storm_id for s in storms]
        init_date, init_hour = init
        entries = []
        for storm in storms:
            ref = storm.mean_track() or (storm.members[0][1] if storm.members else ())
            if not ref:
                print(f"[track] {storm.storm_id}: 无有效轨迹点，跳过")
                continue
            area = {"lon": (min(p.lon for p in ref) - 5.0, max(p.lon for p in ref) + 5.0),
                    "lat": (min(p.lat for p in ref) - 5.0, max(p.lat for p in ref) + 5.0),
                    "name": f"热带气旋 {storm.storm_id}", "cities": None}
            # 与普通地图共用同一套「中纬余弦校正」比例，避免海岸线被拉扁
            map_aspect = auto_map_aspect(area)
            storm_data = {k: (spec.TrackCollection(stream=tc.stream, status="ok",
                                                   storms=(storm,))
                              if isinstance(v, spec.TrackCollection) else v)
                          for k, v in data.items()}
            area_tag = storm.storm_id
            out_png = paths.product_output_dir(
                args.source, init_date, init_hour, area_tag,
                product_name) / paths.png_name(
                init_date, init_hour, args.step, product_name, area_tag, args.resol,
                prefix=adapter.png_prefix)
            meta = dict(init_date=init_date, init_hour=init_hour, step=args.step,
                        resol=args.resol, source=args.source,
                        source_label=adapter.display_name,
                        resol_label=adapter.resol_label(args.resol))
            # 标题固定格式（请求自定义 title 已停用，传了也忽略）
            title = build_title(product_title, meta, area["name"])
            figsize = None
            if getattr(args, "fig_width", None) or getattr(args, "fig_height", None):
                figsize = (args.fig_width or DEFAULT_FIGSIZE[0],
                           args.fig_height or DEFAULT_FIGSIZE[1])
            png = render(layers, storm_data, area, meta, out_png, title=title,
                         basemap=args.basemap, provinces=not args.no_provinces,
                         cities=not args.no_cities, dpi=args.dpi,
                         figsize=figsize, equal_aspect=args.equal_aspect,
                         map_aspect=map_aspect, standard_map=standard_map,
                         strict=strict)
            entries.append({"png": str(png), "storm": storm.storm_id,
                            "areaTag": area_tag, "areaName": area["name"],
                            "extent": {"lon": list(area["lon"]),
                                       "lat": list(area["lat"])},
                            "title": title,
                            "init": f"{init_date:%Y%m%d}{init_hour:02d}",
                            "step": args.step, "product": product_name,
                            "resol": args.resol})
        if not entries:
            raise RuntimeError("台风轨迹点为空，无法出图")
        print(f"[track] 共出 {len(entries)} 张风暴图："
              f"{', '.join(e['storm'] for e in entries)}")
        return {"mode": "tc", "status": "ok", "storms": storm_ids,
                "pngs": entries, "png": entries[0]["png"],
                "source": args.source, "sourceLabel": adapter.display_name,
                "product": product_name, "init": entries[0]["init"],
                "step": args.step, "area": args.area,
                "areaTag": entries[0]["areaTag"], "resol": args.resol}

    area_tag = areas.bbox_tag(bbox) if bbox else args.area

    # 地图框宽高比：缺省按区域跨度 × cos(中纬) 推导地面距离比，
    # 否则中高纬区域会被横向拉宽、省界国界显扁；显式 mapAspect 仍优先。
    map_aspect = args.map_aspect
    if map_aspect is None:
        map_aspect = auto_map_aspect(area)

    init_date, init_hour = init
    out_png = paths.product_output_dir(
        args.source, init_date, init_hour, area_tag,
        product_name) / paths.png_name(
        init_date, init_hour, args.step, product_name, area_tag, args.resol,
        prefix=adapter.png_prefix)
    meta = dict(init_date=init_date, init_hour=init_hour, step=args.step,
                resol=args.resol, source=args.source,
                source_label=adapter.display_name,
                resol_label=adapter.resol_label(args.resol))
    # 标题固定格式（请求自定义 title 已停用，传了也忽略）
    title = build_title(product_title, meta, area["name"])
    figsize = None
    if getattr(args, "fig_width", None) or getattr(args, "fig_height", None):
        figsize = (args.fig_width or DEFAULT_FIGSIZE[0],
                   args.fig_height or DEFAULT_FIGSIZE[1])
    png = render(layers, data, area, meta, out_png, title=title,
                 basemap=args.basemap, provinces=not args.no_provinces,
                 cities=not args.no_cities, dpi=args.dpi,
                 figsize=figsize, equal_aspect=args.equal_aspect,
                 map_aspect=map_aspect, standard_map=standard_map,
                 strict=strict)
    return {
        "mode": "single", "png": str(png), "source": args.source,
        "sourceLabel": adapter.display_name,
        "product": product_name, "init": f"{init_date:%Y%m%d}{init_hour:02d}",
        "step": args.step, "area": args.area, "areaName": area["name"],
        "areaTag": area_tag, "resol": args.resol,
        "elements": element_names(getattr(args, "elements", None)),
        "bbox": areas.bbox_dict(bbox) if bbox else None,
        "extent": {"lon": list(area["lon"]), "lat": list(area["lat"])},
        "title": title,
        "standardMap": standard_map.approval_number if standard_map else None,
        "strictBasemap": strict,
        "storms": storm_ids,
    }


def build_gif(png_paths, out_path, interval_ms):
    """用 Pillow 把等尺寸 PNG 序列拼成循环 GIF 动画。"""
    from PIL import Image  # 延迟导入：只有 gif 模式才需要

    palette = getattr(getattr(Image, "Palette", Image), "ADAPTIVE")
    frames = []
    for path in png_paths:
        with Image.open(path) as im:
            frames.append(im.convert("RGB").convert("P", palette=palette, colors=256))
    frames[0].save(out_path, save_all=True, append_images=frames[1:],
                   duration=int(interval_ms), loop=0, optimize=True)


def make_gifs(ok_entries, prefix, interval_ms):
    """把出图结果按 init 分组拼成 GIF（动画帧必须同一起报时次）。

    ok_entries: run_plot 成功结果列表（含 init/step/png/product/areaTag/resol）。
    返回 [{"init", "gif", "frames", "steps"}]；不足 2 帧的分组跳过。
    """
    groups = {}
    for entry in ok_entries:
        groups.setdefault(entry["init"], []).append(entry)
    gifs = []
    for init in sorted(groups):
        frames = sorted(groups[init], key=lambda e: e["step"])
        if len(frames) < 2:
            continue
        first = frames[0]
        stamp = dt.datetime.strptime(init, "%Y%m%d%H")
        out = Path(first["png"]).parent / paths.gif_name(
            stamp.date(), stamp.hour, first["step"], frames[-1]["step"],
            first["product"], first["areaTag"], first["resol"], prefix=prefix)
        build_gif([e["png"] for e in frames], out, interval_ms)
        print(f"[gif] {out}（{len(frames)} 帧）")
        gifs.append({"init": init, "gif": str(out), "frames": len(frames),
                     "steps": [e["step"] for e in frames]})
    return gifs


def _probe_init(args, adapter, steps):
    """init 未指定时整批只探测一次：锁当天最新可用起报，之后全部 force_init。

    批量/系列模式不再逐产品逐字段重复走时次回退链（那会把"批次未发布"
    变成对每个产品各回退一遍，既慢又会静默下载到不同的起报时次）。
    --no-cache 时探测也强制联网，避免锁到当天缓存里的较早批次。
    """
    if args.init:
        return args.init
    data_root = paths.data_dir(args.source)
    client = _client(args, adapter)
    area = areas.override_area(areas.AREAS[args.area], settings.area_overrides())
    fields = [f for f in spec.FIELDS.values()
              if f.derive is None and f.data_format == "grib"]
    for s in steps:
        for field in fields:
            field_step = s + field.step_delta
            if field_step < 0:
                continue
            try:
                _, init = adapter.load_field(
                    field, field_step, args.resol, data_root, area,
                    client=client, refresh=getattr(args, "no_cache", False),
                    force_init=None)
                print(f"==> 起报时次锁定 {init[0]:%Y-%m-%d} {init[1]:02d}UTC（整批共用）")
                return init
            except Exception:
                continue
    raise RuntimeError(
        "当天（UTC）起报批次无可用数据，无法锁定起报时次；"
        "取历史批次请显式 --init 指定，或等批次发布后重跑")


def _plot_steps(args, adapter, steps):
    """逐时效调用 run_plot，返回逐帧结果列表（系列模式与批量模式共用）。

    init 只探测/锁定一次，整批所有产品、所有时效共用同一时次。
    """
    locked = _probe_init(args, adapter, steps)
    entries = []
    for s in steps:
        item = SimpleNamespace(**{**vars(args), "step": s, "init": locked})
        try:
            entries.append({"step": s, "status": "ok", **run_plot(item, adapter)})
        except Exception as e:  # 单时效失败只影响该帧，不中断整体
            error = f"{type(e).__name__}: {e}"
            print(f"[error] step={s}: {error}", file=sys.stderr)
            entries.append({"step": s, "status": "failed", "error": error})
    return entries


def run_series(args, adapter, steps):
    """单产品多时效：逐 step 出图，可选拼 GIF；结果 mode="series"。"""
    entries = _plot_steps(args, adapter, steps)
    ok = [e for e in entries if e["status"] == "ok"]
    summary = {"mode": "series", "total": len(steps), "success": len(ok),
               "failed": len(steps) - len(ok), "steps": steps,
               "pngs": [e["png"] for e in ok], "stepResults": entries}
    if args.gif:
        gifs = make_gifs(ok, adapter.png_prefix, args.gif_interval)
        if gifs:
            summary["gifs"] = gifs
    print("PLOT_RESULT=" + json.dumps(summary, ensure_ascii=False))
    return 2 if len(ok) < len(steps) else 0


def _normalize_station_steps(steps):
    """规整到官方发布网格：≤144h 每 3h、>144h 每 6h（00/12 UTC 起报）。

    oper 与 enfo 的发布网格相同；网格外时效（如 153h）官方一律 404，
    不剔除的话该步整场下载失败，集合模式还会连带全体成员被过滤。
    """
    kept = []
    for s in steps:
        on_grid = (s % 3 == 0) if s <= 144 else (s % 6 == 0)
        if not on_grid:
            print(f"[skip] 时效 {s}h 不在 enfo 发布网格（≤144h 为 3h 步长、"
                  f">144h 为 6h 步长），已剔除")
        elif s in kept:
            print(f"[skip] 重复时效 {s}h，已去重")
        else:
            kept.append(s)
    return kept


def run_ensemble(args, adapter, steps):
    """单站集合图：逐时效加载 enfo 集合场 + oper 确定性场，插值到站点后出时序图。"""
    if args.source != "ecmwf":
        raise ValueError("集合预报目前仅支持 ecmwf（enfo 流），请 source=ecmwf")
    steps = _normalize_station_steps(steps)
    if len(steps) < 2:
        raise ValueError("单站集合图规整后不足 2 个可用时效（enfo 网格："
                         "≤144h 每 3h、>144h 每 6h；06/18 UTC 起报只到 144h）")
    init_hour = args.init[1] if args.init else None
    if init_hour in (6, 18) and max(steps) > 144:
        raise ValueError("ecmf enfo 06/18 UTC 起报只到 144h；长时效请用 00/12 UTC 起报")
    if not args.offline:
        init = _probe_init(args, adapter, steps)
    else:
        init = args.init
    if not init:
        raise RuntimeError("离线模式无可用集合缓存，请显式指定 init 或去掉 offline")
    init_date, init_hour = init
    if init_hour in (6, 18) and max(steps) > 144:
        raise ValueError("ecmf enfo 06/18 UTC 起报只到 144h；长时效请用 00/12 UTC 起报")
    data_root = paths.data_dir(args.source)
    point = args.point
    # 裁剪框只用于内存裁网格：集合 GRIB 仍按成员×时效整体下载
    area = {"lon": (point["lon"] - 0.8, point["lon"] + 0.8),
            "lat": (point["lat"] - 0.8, point["lat"] + 0.8),
            "name": point["name"], "cities": None}
    meta = dict(init_date=init_date, init_hour=init_hour, step=steps[-1],
                resol=args.resol, source=args.source,
                source_label=adapter.display_name,
                resol_label=adapter.resol_label(args.resol))
    control_fields = {"ens_t2m": "t2m", "ens_tp": "tp"}
    # members<50 时只下载前 N 个成员（官方 number 关键字按段取，能省流量）；
    # 默认 50 不传 number = 全量。缓存文件是全成员的，读取端仍按 members 截取
    ens_numbers = (list(range(1, args.members + 1))
                   if args.members and args.members < 50 else None)
    # 并发下载：每线程独立 Client（requests.Session / ecmwf-opendata Client
    # 都不宜跨线程共享；offline 时为 None，纯走缓存）
    ENSEMBLE_WORKERS = 8
    _tls = threading.local()

    def thread_client():
        # 不能走 _client() 的进程级缓存——多线程必须各持独立 Client
        c = getattr(_tls, "client", None)
        if c is None:
            c = _tls.client = (
                None if args.offline
                else adapter.make_client(args.resol,
                                         getattr(args, "mirror", "azure")))
        return c

    pngs, summaries, errors = [], [], []
    for element in args.elements:
        field = spec.FIELDS[element]
        control = spec.FIELDS[control_fields[element]]
        series = station.EnsembleSeries(
            name=element, label=field.label, units=field.units,
            station=point["name"], lat=point["lat"], lon=point["lon"],
            steps=tuple(steps), init=init, resol=args.resol)
        control_values = []

        def _load_step(step):
            """并发任务：下载一个时效的集合场 + 确定性场并插值到站点。"""
            c = thread_client()
            da, this_init = adapter.load_field(
                field, step, args.resol, data_root, area,
                client=c, refresh=args.refresh, force_init=init,
                number=ens_numbers)
            if this_init != init:
                raise RuntimeError(f"时效 {step}h 起报时次 {this_init} 与 {init} 不一致")
            values = station.point_values(da, point["lat"], point["lon"])
            numbers = ([int(n) for n in da.number.values]
                       if "number" in da.dims else list(range(1, len(values) + 1)))
            cda, _ = adapter.load_field(
                control, step, args.resol, data_root, area,
                client=c, refresh=args.refresh, force_init=init)
            cvalue = float(station.point_values(cda, point["lat"], point["lon"])[0])
            return numbers, values, cvalue

        results, step_errors = {}, {}
        with ThreadPoolExecutor(max_workers=ENSEMBLE_WORKERS) as pool:
            futures = {pool.submit(_load_step, s): s for s in steps}
            for fut in as_completed(futures):
                s = futures[fut]
                try:
                    results[s] = fut.result()
                except Exception as e:
                    step_errors[s] = f"{type(e).__name__}: {e}"
                    print(f"[ensemble] {element} f{s:03d} 失败：{step_errors[s]}")
        for step in steps:          # 按时效顺序回填，成员时序与 steps 对齐
            if step in step_errors:
                errors.append({"element": element, "step": step,
                               "error": step_errors[step]})
                continue
            numbers, values, cvalue = results[step]
            for number, value in zip(numbers[:args.members], values[:args.members]):
                series.members.setdefault(number, []).append(float(value))
            control_values.append(cvalue)
            print(f"[ensemble] {element} f{step:03d}: "
                  f"{len(values)} 个成员，控制 {cvalue:.2f}")
        series.members = {n: tuple(v) for n, v in series.members.items()
                          if len(v) == len(steps)}
        series.control = tuple(control_values)
        if not series.members:
            continue
        tag = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", point["name"]).strip("_") or "point"
        out_dir = paths.product_output_dir(args.source, init_date, init_hour, tag, element)
        png = out_dir / paths.span_name(
            init_date, init_hour, steps[0], steps[-1], element, tag, args.resol,
            prefix=adapter.png_prefix)
        render_ensemble(series, meta, png, dpi=args.dpi)
        pngs.append(str(png))
        summaries.append({"element": element, "label": field.label, "png": str(png),
                          "members": len(series.members), "steps": list(steps)})
    if not pngs:
        raise RuntimeError(f"单站集合图全部失败：{errors[:3]}")
    result = {"mode": "ensemble", "ok": not errors,
              "pngs": pngs, "series": summaries,
              "point": point, "source": args.source,
              "sourceLabel": adapter.display_name, "resol": args.resol,
              "init": f"{init_date:%Y%m%d}{init_hour:02d}", "steps": steps,
              "errors": errors}
    print("PLOT_RESULT=" + json.dumps(result, ensure_ascii=False))
    return 2 if errors else 0


# 单站确定性时序剖面图的固定要素组：层次候选，取当前源 r/t/u/v 的公共层
# （与两源 fields.py 的 PL_LEVELS 一致，用户拍板 2026-12-09：1000~100 hPa 十层）
PROFILE_LEVEL_CANDIDATES = (1000, 925, 850, 700, 600, 500, 400, 300, 200, 100)


def _profile_plan():
    """当前注册表的剖面取数计划：(r/t/u/v 公共层, w 层)。

    w 是可选层：缺注册的源（如 GFS 仅 500/700 hPa）不取数、不画 ω 等值线；
    r/t/u/v 公共层不足 3 层的源视为不支持剖面图。
    """
    levels = [lv for lv in PROFILE_LEVEL_CANDIDATES
              if all(f"{v}{lv}" in spec.FIELDS for v in ("r", "t", "u", "v"))]
    omega = [lv for lv in levels if f"w{lv}" in spec.FIELDS]
    return levels, omega


def run_point_series(args, adapter, steps):
    """单站确定性时序剖面图：时间 × 气压层综合廓线（对标业务单点综合廓线图）。

    固定要素组（elements 不开放选择）：RH 填色 + 温度/垂直速度等值线 + 全层
    风羽；层次取当前源 r/t/u/v 的公共层（EC 1000~200 hPa 八层、GFS 925~200 五层）。
    时效规整与 06/18 90h 上限仅 EC oper 适用。
    """
    levels, omega_levels = _profile_plan()
    if len(levels) < 3:
        raise ValueError(f"数据源 {args.source} 缺少气压层 r/t/u/v 字段，"
                         f"不支持单站时序剖面图")
    names = ([f"{v}{lv}" for lv in levels for v in ("r", "t", "u", "v")]
             + [f"w{lv}" for lv in omega_levels])
    # 官方发布网格规整：EC ≤144h 每 3h、>144h 每 6h；GFS ≤120h 每 3h、>120h 每 6h
    # （GFS 的 6 小时层 123/129/… 不在 EC 网格上，不能套用同一套剔除规则）
    if args.source == "ecmwf":
        steps = _normalize_station_steps(steps)
    else:
        steps = sorted({s for s in steps if s % 3 == 0})
    if len(steps) < 2:
        raise ValueError("单站剖面图规整后不足 2 个可用时效（官方网格："
                         "≤144h 每 3h、>144h 每 6h；06/18 UTC 起报只到 90h）")
    # 90h 上限与发布网格都是 EC oper 的口径；GFS 0.25° 是 ≤120h 每 3h、>120h 每 6h
    if args.source == "ecmwf" and args.init and args.init[1] in (6, 18) and max(steps) > 90:
        raise ValueError("oper 06/18 UTC 起报只到 90h；长时效请用 00/12 UTC 起报")
    if not args.offline:
        init = _probe_init(args, adapter, steps)
    else:
        init = args.init
    if not init:
        raise RuntimeError("离线模式无可用缓存，请显式指定 init 或去掉 offline")
    init_date, init_hour = init
    if args.source == "ecmwf" and init_hour in (6, 18) and max(steps) > 90:
        raise ValueError("oper 06/18 UTC 起报只到 90h；长时效请用 00/12 UTC 起报")

    data_root = paths.data_dir(args.source)
    point = args.point
    # 裁剪框只用于内存裁网格：下载仍是按成员×时效的官方分段
    area = {"lon": (point["lon"] - 0.8, point["lon"] + 0.8),
            "lat": (point["lat"] - 0.8, point["lat"] + 0.8),
            "name": point["name"], "cities": None}
    meta = dict(init_date=init_date, init_hour=init_hour, step=steps[-1],
                resol=args.resol, source=args.source,
                source_label=adapter.display_name,
                resol_label=adapter.resol_label(args.resol))

    POINT_WORKERS = 8
    _tls = threading.local()

    def thread_client():
        # 不能走 _client() 的进程级缓存——多线程必须各持独立 Client
        c = getattr(_tls, "client", None)
        if c is None:
            c = _tls.client = (
                None if args.offline
                else adapter.make_client(args.resol,
                                         getattr(args, "mirror", "azure")))
        return c

    def _load_point(name, step):
        field = spec.FIELDS[name]
        da, this_init = adapter.load_field(
            field, step + field.step_delta, args.resol, data_root, area,
            client=thread_client(), refresh=args.refresh, force_init=init)
        if this_init != init:
            raise RuntimeError(f"时效 {step}h 起报时次 {this_init} 与 {init} 不一致")
        return float(station.point_values(da, point["lat"], point["lon"])[0])

    results, step_errors = {}, {}
    with ThreadPoolExecutor(max_workers=POINT_WORKERS) as pool:
        futures = {pool.submit(_load_point, n, s): (n, s)
                   for n in names for s in steps}
        for fut in as_completed(futures):
            key = futures[fut]
            try:
                results[key] = fut.result()
            except Exception as e:
                step_errors[key] = f"{type(e).__name__}: {e}"
                print(f"[point_series] {key[0]} f{key[1]:03d} 失败：{step_errors[key]}")

    def _grid(var, grid_levels):
        grid = np.full((len(grid_levels), len(steps)), np.nan)
        for li, lv in enumerate(grid_levels):
            for si, s in enumerate(steps):
                val = results.get((f"{var}{lv}", s))
                if val is not None:
                    grid[li, si] = val
        return grid

    grids = {var: _grid(var, levels) for var in ("r", "t", "u", "v")}
    grids["w"] = _grid("w", omega_levels) if omega_levels else None
    valid = [i for i in range(len(steps))
             if not np.isnan(grids["r"][:, i]).all()]
    if len(valid) < 2:
        raise RuntimeError(f"单站剖面图可用时效不足 2 个："
                           f"{list(step_errors.items())[:3]}")

    tag = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", point["name"]).strip("_") or "point"
    out_dir = paths.product_output_dir(args.source, init_date, init_hour, tag,
                                       "point_series")
    png = out_dir / paths.span_name(
        init_date, init_hour, steps[0], steps[-1], "profile", tag, args.resol,
        prefix=adapter.png_prefix)
    render_profile(grids, levels, omega_levels, steps, meta, point, png, dpi=args.dpi)
    summaries = [{"element": var,
                  "units": spec.FIELDS[f"{var}{levels[0]}"].units,
                  "levels": list(levels),
                  "values": grids[var].tolist()}
                 for var in ("r", "t", "u", "v")]
    if omega_levels:
        summaries.append({"element": "w",
                          "units": spec.FIELDS[f"w{omega_levels[0]}"].units,
                          "levels": list(omega_levels),
                          "values": grids["w"].tolist()})
    result = {"mode": "point_series", "ok": not step_errors, "png": str(png),
              "levels": list(levels), "omegaLevels": list(omega_levels),
              "series": summaries, "point": point, "source": args.source,
              "sourceLabel": adapter.display_name, "resol": args.resol,
              "init": f"{init_date:%Y%m%d}{init_hour:02d}", "steps": steps,
              "errors": [{"element": k[0], "step": k[1], "error": v}
                         for k, v in step_errors.items()]}
    print("PLOT_RESULT=" + json.dumps(result, ensure_ascii=False))
    return 2 if step_errors else 0


def run_batch(args, adapter, steps):
    """把所有（或指定的）产品 × 所有时效各画一遍；单产品/单时效失败不影响其余。"""
    names = sorted(spec.PRODUCTS) if args.all_products else list(args.products)
    unknown = [n for n in names if n not in spec.PRODUCTS]
    if unknown:
        raise ValueError(f"未知产品 {unknown}，可用产品：{sorted(spec.PRODUCTS)}")

    results = []
    for name in names:
        layers = [spec.LAYERS[n] for n in spec.PRODUCTS[name].layers]
        need = spec.required_step(layers)
        usable = [s for s in steps if s >= need]
        skipped = [s for s in steps if s < need]
        if not usable:
            reason = f"全部时效 step < minStep={need}"
            print(f"[skip] {name}: {reason}")
            results.append({"product": name, "status": "skipped", "reason": reason})
            continue
        if skipped:
            print(f"[skip] {name}: 低于 minStep={need} 的时效已跳过 {skipped}")
        item = SimpleNamespace(**{
            **vars(args), "product": name, "elements": None, "layers": None,
            "products": None, "all_products": False, "describe": False,
            "capabilities": False,
            "request": None, "request_file": None,
            "title": None,   # 批量时逐产品用自己的中文标题，不复用单图自定义标题
        })
        entries = _plot_steps(item, adapter, usable)
        ok = [e for e in entries if e["status"] == "ok"]
        result = {"product": name, "status": "ok" if ok else "failed",
                  "steps": usable, "stepResults": entries}
        if skipped:
            result["skippedSteps"] = skipped
        if ok:
            result["pngs"] = [e["png"] for e in ok]
            if args.gif:
                gifs = make_gifs(ok, adapter.png_prefix, args.gif_interval)
                if gifs:
                    result["gifs"] = gifs
        else:
            result["error"] = next((e.get("error") for e in entries), None)
        results.append(result)

    status_count = {s: sum(1 for r in results if r["status"] == s)
                    for s in ("ok", "failed", "skipped")}
    print("PLOT_RESULT=" + json.dumps({
        "mode": "batch", "total": len(results),
        "success": status_count["ok"], "failed": status_count["failed"],
        "skipped": status_count["skipped"],
        "init": (f"{args.init[0]:%Y%m%d}{args.init[1]:02d}" if args.init else None),
        "step": args.step, "steps": steps, "resol": args.resol, "area": args.area,
        "results": results,
    }, ensure_ascii=False))
    return 2 if status_count["failed"] else 0


def _fail(error):
    """业务错误统一出口：退出码 2；stderr [error] 兼容旧读法，stdout 末行
    PLOT_RESULT={"ok":false,...} 让只看 stdout 的调用方也能拿到错误信息。"""
    message = f"{type(error).__name__}: {error}"
    print(f"[error] {message}", file=sys.stderr)
    print("PLOT_RESULT=" + json.dumps(
        {"ok": False, "error": str(error),
         "errorType": type(error).__name__}, ensure_ascii=False))
    return 2


def _collect_color_anchors():
    """从已激活源注册的填色层收集 palette → 锚点颜色数（保存校验用）。"""
    result = {}
    for layer in spec.LAYERS.values():
        if layer.kind in spec.FILL_KINDS and layer.palette:
            colors = layer.colors
            if isinstance(colors, (list, tuple)) and colors:
                result.setdefault(layer.palette, len(colors))
    return result


def _run_save_settings(argv):
    """--save-settings：直接读 patch 文件，不走绘图请求的字段校验。"""
    parser = build_parser()
    ns = parser.parse_args(argv)
    if not ns.request_file:
        raise ValueError("--save-settings 必须用 --request-file 传 patch JSON")
    text = Path(ns.request_file).read_text(encoding="utf-8-sig")
    try:
        patch = json.loads(text.lstrip("\ufeff"))
    except json.JSONDecodeError as e:
        raise ValueError(f"保存 patch JSON 解析失败：{e}") from e
    registry.load(ns.source)
    COLOR_ANCHORS.update(_collect_color_anchors())
    result = save_settings(patch)
    print("PLOT_RESULT=" + json.dumps(
        {"ok": True, "mode": "save", **result}, ensure_ascii=False))
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--save-settings" in argv:
        try:
            return _run_save_settings(argv)
        except Exception as e:
            return _fail(e)
    try:
        args = build_request(argv)
        adapter = registry.load(args.source)
        args.resol = args.resol or adapter.default_resol
        if args.resol not in adapter.resols:
            raise ValueError(
                f"{args.source} 不支持 resol={args.resol!r}，可用：{list(adapter.resols)}")
    except Exception as e:  # CLI 边界：所有业务异常统一退出码 2 + [error] 前缀
        return _fail(e)
    if args.describe:
        try:
            print(json.dumps(describe(args, adapter), ensure_ascii=False, indent=2))
            return 0
        except Exception as e:
            return _fail(e)
    if getattr(args, "capabilities", False):
        try:
            # 纯 JSON 单行输出（无前缀标记），Java 直接按整个 stdout 解析
            print(json.dumps(capabilities(), ensure_ascii=False,
                             separators=(",", ":")))
            return 0
        except Exception as e:
            return _fail(e)
    if getattr(args, "point", None) is not None:
        try:
            steps = expand_steps(args.step, args.steps, args.step_range)
            if args.plot_type == "point_series":
                return run_point_series(args, adapter, steps)
            if args.plot_type == "profile":
                return run_point_profile(args, adapter, steps)
            return run_ensemble(args, adapter, steps)
        except Exception as e:
            return _fail(e)
    if args.all_products or args.products:
        try:
            return run_batch(args, adapter,
                             expand_steps(args.step, args.steps, args.step_range))
        except Exception as e:
            return _fail(e)
    steps = expand_steps(args.step, args.steps, args.step_range)
    if len(steps) > 1 or args.gif:
        try:
            return run_series(args, adapter, steps)
        except Exception as e:
            return _fail(e)
    args.step = steps[0]
    try:
        result = run_plot(args, adapter)
    except Exception as e:
        return _fail(e)
    result["ok"] = True   # 与失败路径的 {"ok": false, "error": ...} 对称，方便统一解析
    print("PLOT_RESULT=" + json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
