# -*- coding: utf-8 -*-
"""数值预报绘图统一入口（供 Spring Boot ProcessBuilder 调用）。

    python plot.py --offline --product t2m --resol 0p1
    python plot.py --offline --elements t2m,wind10 --bbox 109.4,20,117.5,25.7
    python plot.py --request-file request.json      # Java 端推荐：一次传完整请求
    python plot.py --describe                       # 机器可读的能力清单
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
from pathlib import Path
from types import SimpleNamespace

import core.bootstrap  # noqa: F401  必须最先导入：注入 eccodes DLL 路径
from core import areas, paths, settings, spec
from core import standard_map as sm
from core.render import DEFAULT_FIGSIZE, DEFAULT_MAP_ASPECT, build_title, render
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
})


def build_parser():
    parser = argparse.ArgumentParser(description="ECMWF 数值预报绘图")
    area_default = settings.runtime("area", "china")
    if area_default not in areas.AREAS:
        area_default = "china"
    parser.add_argument("--source", choices=SOURCES, default="ecmwf", help="数据源")
    parser.add_argument("--product", help="预定义产品，见 --list-products")
    parser.add_argument("--layers", help="自由叠图：逗号分隔的图层名")
    parser.add_argument("--elements", help="要素 ID，逗号分隔；1~N 个，多个按顺序叠加")
    parser.add_argument("--bbox", help="自定义范围 lonMin,latMin,lonMax,latMax")
    parser.add_argument("--request", help="完整请求 JSON 字符串")
    parser.add_argument("--request-file", help="完整请求 JSON 文件路径（UTF-8，推荐）")
    parser.add_argument("--title", help="自定义标题，覆盖自动标题")
    parser.add_argument("--list-products", action="store_true", help="列出已注册产品/图层/字段")
    parser.add_argument("--describe", action="store_true",
                        help="输出机器可读的能力清单（要素/区域/参数）")
    parser.add_argument("--all-products", action="store_true",
                        help="批量出图：把所有已注册产品各画一遍")
    parser.add_argument("--products", help="批量出图：逗号分隔的产品名（--all-products 的子集）")
    parser.add_argument("--step", type=int, default=int(settings.runtime("step", 24)),
                        help="预报时效（小时）")
    parser.add_argument("--steps", help="多时效批量：逗号分隔小时，如 0,6,12,24；与 --step 互斥")
    parser.add_argument("--step-range", nargs=3, type=int, default=None,
                        metavar=("START", "END", "INTERVAL"),
                        help="多时效批量：起止时效与间隔小时，如 --step-range 0 72 3")
    parser.add_argument("--gif", action="store_true",
                        help="把多时效 PNG 帧拼成循环 GIF 动画（需至少 2 个可用时效）")
    parser.add_argument("--gif-interval", type=int,
                        default=int(settings.runtime("gifInterval", 600)),
                        help="GIF 每帧停留毫秒")
    parser.add_argument("--init", help="指定起报时次 YYYYMMDDHH，强制所有字段同一时次")
    parser.add_argument("--area", choices=areas.AREAS.keys(), default=area_default)
    parser.add_argument("--resol", default=None,
                        help="格点分辨率，留空用该数据源默认值（见 --describe 的 resols）")
    parser.add_argument("--basemap", choices=BASEMAPS,
                        default=settings.runtime("basemap", "10m"))
    parser.add_argument("--mirror", choices=("azure", "aws", "ecmwf"),
                        default=settings.runtime("mirror", "azure"),
                        help="EC 数据镜像（GFS 忽略）：azure=微软云官方复制源，实测国内最快最稳")
    parser.add_argument("--standard-map", help="标准地图清单 JSON 路径（带审图号的边界数据）")
    parser.add_argument("--strict-basemap", action="store_true",
                        help="底图加载失败即报错退出，不允许残缺底图出图")
    parser.add_argument("--dpi", type=int, default=int(settings.runtime("dpi", 150)))
    parser.add_argument("--figwidth", "--fig-width", dest="fig_width", type=float,
                        default=None, help="画布宽度（英寸，默认 15）")
    parser.add_argument("--figheight", "--fig-height", dest="fig_height", type=float,
                        default=None, help="画布高度（英寸，默认 14.4）")
    parser.add_argument("--equal-aspect", action="store_true",
                        help="恢复严格等比例地图（默认按 map-aspect 展开）")
    parser.add_argument("--map-aspect", type=float, default=None,
                        help="地图框宽高比（缺省按区域经纬跨度自动推导，中国区=1.75；"
                             "1.75 为严格等比例）")
    parser.add_argument("--no-provinces", action="store_true", help="不叠加省界")
    parser.add_argument("--no-cities", action="store_true",
                        help="不叠加区域配置的市级边界与市名（如广东省）")
    parser.add_argument("--offline", action="store_true", help="只用本地缓存，不联网")
    parser.add_argument("--refresh", action="store_true", help="在线模式强制重新拉数")
    parser.add_argument("--no-cache", action="store_true",
                        help="完全跳过缓存读取（含起报时次探测），强制联网重新下载并覆盖缓存；"
                             "与 --offline 互斥")
    parser.add_argument("--basin", default=settings.runtime("basin", "w"),
                        help="台风轨迹洋区过滤（仅 tc_track 用）：w/e/l/s/p，"
                             "逗号分隔多选，all=不过滤；默认 w 西北太平洋")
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
    except json.JSONDecodeError as e:
        raise ValueError(f"请求 JSON 解析失败：{e}") from e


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


def build_request(argv=None):
    """CLI 参数打底，JSON 请求覆盖；返回统一的 SimpleNamespace 供主流程使用。"""
    raw = vars(build_parser().parse_args(argv)).copy()
    payload = load_request(raw_to_args(raw))
    settings.apply_request_overrides(payload.get("custom_config"))
    raw.update(settings.runtime_overrides())
    for key in ("offline", "refresh", "no_cache", "equal_aspect", "strict_basemap",
                "all_products", "gif"):
        if key in payload:
            payload[key] = _as_bool(payload[key], key)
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
        if key in payload:
            try:
                payload[key] = float(payload[key])
            except (TypeError, ValueError) as e:
                raise ValueError(f"请求字段 {key} 必须是数值") from e
    raw.update(payload)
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
    if raw["map_aspect"] is not None and not 0.8 <= raw["map_aspect"] <= 3.0:
        raise ValueError(f"map_aspect 需在 0.8~3.0 之间，收到 {raw['map_aspect']}")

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
                                         "优先级高于 config/settings.yaml"},
                "resol": {"type": "string", "default": adapter.default_resol,
                          "desc": f"该源可用分辨率：{list(adapter.resols)}"},
                "source": {"type": "string", "default": "ecmwf",
                           "desc": f"数据源，可用：{list(SOURCES)}；切换后要素清单随之变化"},
                "basemap": {"type": "string", "default": "10m"},
                "dpi": {"type": "int", "default": 150, "range": [50, 600]},
                "provinces": {"type": "bool", "default": True, "desc": "是否叠省界"},
                "cities": {"type": "bool", "default": True, "desc": "是否叠区域配置的市界/市名"},
                "title": {"type": "string", "desc": "自定义标题，覆盖自动标题"},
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
                "mapAspect": {"type": "float", "default": None, "range": [0.8, 3.0],
                              "desc": "地图框宽高比；缺省按区域经纬跨度自动推导"
                                      "（方形经纬度等比例，中国区=1.75），显式传参覆盖"},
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


def resolve_layers(args):
    """返回 (图层列表, 中文标题主体, 组合 ID)；产品、要素、自由组合都只是图层列表。

    风格只有一套：不管走预置产品还是自由叠图，图层观感（颜色/透明度/旗长）
    都以 LayerSpec 注册的原风格为准，出图方式不改变观感。
    """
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
    return [spec.apply_style(layer) for layer in layers], title, combo


def list_products():
    return {
        "products": {name: {"title": p.title, "layers": list(p.layers)}
                     for name, p in spec.PRODUCTS.items()},
        "layers": sorted(spec.LAYERS),
        "fields": {name: {"param": f.param, "levtype": f.levtype,
                          "levelist": f.levelist, "units": f.units, "label": f.label,
                          "requires": list(f.requires), "step_delta": f.step_delta}
                   for name, f in spec.FIELDS.items()},
    }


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
        basins = _basin_set(getattr(args, "basin", "w"))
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
            # 地图框宽高比按真实跨度 + 纬度余弦校正计算（cos φ = 纬圈收缩率），
            # 否则沿用中国区默认 1.45 会把窄高视野的海岸线纵向拉伸
            lat_mid = 0.5 * (area["lat"][0] + area["lat"][1])
            map_aspect = max(1.2, min(4.5, (area["lon"][1] - area["lon"][0])
                                      * math.cos(math.radians(lat_mid))
                                      / (area["lat"][1] - area["lat"][0])))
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
            title = (getattr(args, "title", None)
                     or build_title(product_title, meta, area["name"]))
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

    # 地图框宽高比：缺省按区域经纬跨度推导（方形经纬度等比例，PlateCarree
    # 惯例）。固定 1.45 是按中国区调的，会把窄高/宽扁的区域（东亚、西北
    # 太平洋）压扁；显式 --map-aspect / mapAspect 仍然优先。
    map_aspect = args.map_aspect
    if map_aspect is None:
        map_aspect = max(0.8, min(3.0, (area["lon"][1] - area["lon"][0])
                                  / max(area["lat"][1] - area["lat"][0], 0.1)))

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
    title = getattr(args, "title", None) or build_title(product_title, meta, area["name"])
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
            "list_products": False, "request": None, "request_file": None,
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
    print(f"[error] {type(error).__name__}: {error}", file=sys.stderr)
    return 2


def main(argv=None):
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
    if args.list_products:
        print(json.dumps(list_products(), ensure_ascii=False, indent=2))
        return 0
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
    print("PLOT_RESULT=" + json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
