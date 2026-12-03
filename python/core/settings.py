# -*- coding: utf-8 -*-
"""外部默认配置：python/config/settings.json（json5，支持 // 注释）+ Java 请求里的 custom_config。

分层优先级（低 → 高）：
    代码内置默认值 < settings.json 全局 < settings.json 产品级 < request JSON

文件四大段：
    runtime   运行默认值（step/dpi 等，可被请求覆盖）
    areas     预设区域表
    styles    全局样式：palettes（色板）+ layers（图层颜色）；不按数据源区分，
              EC/GFS 同名图层一起变——分源需求由产品级配色覆盖
    products  全部产品定义（唯一来源）：{源: [ {name, title, layers|elements, styles} ]}
              name=英文名：请求引用与输出路径/文件名的唯一标识；
              title=中文名：仅展示（图上标题/前端列表），不参与请求匹配与路径。
              产品级 styles 只覆盖该产品引用的图层颜色

每个绘图请求都是新进程，配置每次重新读取，不需要热加载。
台风等级阈值、物理常数、数据格式协议不属于配置，仍在代码里。
"""
import re
from pathlib import Path

import json5

SETTINGS_PATH = Path(__file__).resolve().parents[1] / "config" / "settings.json"

_SECTIONS = frozenset({"runtime", "areas", "styles", "products"})
_REQUEST_KEYS = frozenset({"runtime", "area", "style"})
_RUNTIME_KEYS = frozenset({
    "step", "area", "basemap", "mirror", "dpi", "gifInterval", "basin", "resol",
})
_AREA_KEYS = frozenset({"name", "cities"})


def _snake(key):
    return re.sub(r"(?<!^)(?=[A-Z])", "_", str(key)).lower()


def _clean_layers(mapping):
    """图层表里 _ 开头的键/字段都是注释，读取时忽略。"""
    clean = {}
    for name, cfg in mapping.items():
        if name.startswith("_") or not isinstance(cfg, dict):
            continue
        clean[name] = {k: v for k, v in cfg.items() if not k.startswith("_")}
    return clean


# 产品英文名：请求引用与输出路径/文件名的唯一标识，必须保证路径安全
_PRODUCT_NAME = re.compile(r"^[a-z][a-z0-9_]*$")


def _load_products(payload):
    """校验 products 段（新结构：{源: [ {name, title, layers|elements, styles} ]}）。

    两套名字的分工：英文名 name 用于请求引用（product/products/elements）与
    输出路径、文件名；中文名 title 仅用于展示，请求里传中文名不会被识别。
    图层/要素引用的合法性由 spec.activate() 注册时校验。
    """
    products = payload.get("products") or {}
    if not isinstance(products, dict):
        raise ValueError("settings.products 必须是对象")
    cleaned = {}
    for source, items in products.items():
        if source.startswith("_"):
            continue
        if not isinstance(items, list):
            raise ValueError(
                f"settings.products.{source} 必须是数组，元素形如 "
                '{"name": "t2m", "title": "2米温度", "layers": [...]}')
        cleaned[source] = {}
        for item in items:
            if not isinstance(item, dict):
                raise ValueError(f"settings.products.{source} 的元素必须是对象")
            name = item.get("name")
            if not isinstance(name, str) or not _PRODUCT_NAME.fullmatch(name):
                raise ValueError(
                    f"settings.products.{source} 存在非法英文名 {name!r}："
                    "须为小写字母开头，仅含小写字母/数字/下划线")
            if name in cleaned[source]:
                raise ValueError(f"settings.products.{source} 英文名重复：{name}")
            title = item.get("title")
            if not isinstance(title, str) or not title.strip():
                raise ValueError(f"settings.products.{source}.{name} 缺少必填的中文标题 title")
            layers, elements = item.get("layers"), item.get("elements")
            if bool(layers) == bool(elements):
                raise ValueError(
                    f"settings.products.{source}.{name} 的 layers 与 elements 必须二选一")
            for key, value in (("layers", layers), ("elements", elements)):
                if value and (not isinstance(value, list) or not value
                              or not all(isinstance(v, str) and v.strip() for v in value)):
                    raise ValueError(
                        f"settings.products.{source}.{name}.{key} 必须是非空字符串数组")
            styles_cfg = item.get("styles") or {}
            if not isinstance(styles_cfg, dict) or not all(
                    isinstance(v, dict) for v in styles_cfg.values()):
                raise ValueError(
                    f"settings.products.{source}.{name}.styles 必须是 {{图层名: {{字段: 值}}}}")
            cleaned[source][name] = {
                "title": title,
                **({"layers": list(layers)} if layers else {}),
                **({"elements": list(elements)} if elements else {}),
                "styles": {k: dict(v) for k, v in styles_cfg.items()
                           if not k.startswith("_")},
            }
    return cleaned


def _load():
    if not SETTINGS_PATH.exists():
        return {"runtime": {}, "areas": {}, "styles": {"layers": {}, "palettes": {}},
                "products": {}}
    payload = json5.loads(SETTINGS_PATH.read_text(encoding="utf-8-sig"))
    if not isinstance(payload, dict):
        raise ValueError(f"{SETTINGS_PATH} 顶层必须是对象")
    unknown = set(payload) - _SECTIONS
    if unknown:
        raise ValueError(f"{SETTINGS_PATH} 含未知配置段 {sorted(unknown)}")
    styles = payload.get("styles") or {}
    if not isinstance(styles, dict):
        raise ValueError("settings.styles 必须是对象")
    if "sources" in styles:
        raise ValueError(
            "settings.styles 不再支持 sources 段：EC/GFS 同名图层颜色一起变，"
            "分源需求请写在 products.<源>.<产品>.styles")
    layers = styles.get("layers") or {}
    if not isinstance(layers, dict):
        raise ValueError("settings.styles.layers 必须是对象")
    palettes = styles.get("palettes") or {}
    if not isinstance(palettes, dict):
        raise ValueError("settings.styles.palettes 必须是对象")
    for name, cfg in palettes.items():
        if name.startswith("_"):
            continue
        if not isinstance(cfg, dict) or not isinstance(cfg.get("colors"), list):
            raise ValueError(f"settings.styles.palettes.{name}.colors 必须是数组")
    return {
        "runtime": payload.get("runtime") or {},
        "areas": payload.get("areas") or {},
        "styles": {"layers": _clean_layers(layers),
                   "palettes": {k: v for k, v in palettes.items()
                                if not k.startswith("_")}},
        "products": _load_products(payload),
    }


DATA = _load()
_REQUEST = {"runtime": {}, "area": {},
            "style": {"layers": {}, "sources": {}, "palettes": {}}}


def reset_request_overrides():
    _REQUEST["runtime"] = {}
    _REQUEST["area"] = {}
    _REQUEST["style"] = {"layers": {}, "sources": {}, "palettes": {}}


def apply_request_overrides(value):
    """接收 request JSON 的 customConfig，校验结构后存为本次进程的高优先级配置。"""
    reset_request_overrides()
    if value is None:
        return
    if not isinstance(value, dict):
        raise ValueError("customConfig 必须是对象")
    unknown = set(value) - _REQUEST_KEYS
    if unknown:
        raise ValueError(f"customConfig 含未知字段 {sorted(unknown)}")

    runtime = value.get("runtime") or {}
    if not isinstance(runtime, dict):
        raise ValueError("customConfig.runtime 必须是对象")
    bad = set(runtime) - _RUNTIME_KEYS
    if bad:
        raise ValueError(f"customConfig.runtime 含未知字段 {sorted(bad)}")
    _REQUEST["runtime"] = dict(runtime)

    area = value.get("area") or {}
    if not isinstance(area, dict):
        raise ValueError("customConfig.area 必须是对象")
    bad = set(area) - _AREA_KEYS
    if bad:
        raise ValueError(f"customConfig.area 含未知字段 {sorted(bad)}")
    _REQUEST["area"] = dict(area)

    style = value.get("style") or {}
    if not isinstance(style, dict):
        raise ValueError("customConfig.style 必须是对象")
    bad = set(style) - {"layers", "sources", "palettes"}
    if bad:
        raise ValueError(f"customConfig.style 含未知字段 {sorted(bad)}")
    layers = style.get("layers") or {}
    if not isinstance(layers, dict):
        raise ValueError("customConfig.style.layers 必须是对象")
    for name, overrides in layers.items():
        if not isinstance(overrides, dict):
            raise ValueError(f"customConfig.style.layers.{name} 必须是对象")
    sources = style.get("sources") or {}
    if not isinstance(sources, dict):
        raise ValueError("customConfig.style.sources 必须是对象")
    request_sources = {}
    for source, cfg in sources.items():
        if not isinstance(cfg, dict) or set(cfg) - {"layers"}:
            raise ValueError(f"customConfig.style.sources.{source} 只能含 layers")
        source_layers = cfg.get("layers") or {}
        if not isinstance(source_layers, dict):
            raise ValueError(f"customConfig.style.sources.{source}.layers 必须是对象")
        for name, overrides in source_layers.items():
            if not isinstance(overrides, dict):
                raise ValueError(
                    f"customConfig.style.sources.{source}.layers.{name} 必须是对象")
        request_sources[source] = {"layers": dict(source_layers)}
    palettes = style.get("palettes") or {}
    if not isinstance(palettes, dict):
        raise ValueError("customConfig.style.palettes 必须是对象")
    request_palettes = {}
    for name, cfg in palettes.items():
        colors = cfg.get("colors") if isinstance(cfg, dict) else cfg
        if (not isinstance(colors, list) or not colors
                or not all(isinstance(c, str) for c in colors)):
            raise ValueError(f"customConfig.style.palettes.{name} 必须是非空颜色数组")
        request_palettes[name] = list(colors)
    _REQUEST["style"] = {"layers": dict(layers), "sources": request_sources,
                         "palettes": request_palettes}


def runtime(name, default=None):
    """取运行默认值：请求覆盖 > settings.json > 代码兜底。"""
    return _REQUEST["runtime"].get(name, DATA["runtime"].get(name, default))


def runtime_overrides():
    """给 build_request 用：把请求覆盖转成 CLI 参数用的 snake_case 键。"""
    return {_snake(k): v for k, v in _REQUEST["runtime"].items()}


def areas():
    """预设区域表；lon/lat 统一成 tuple，避免 JSON 数组和原代码语义不一致。"""
    result = {}
    for name, cfg in DATA["areas"].items():
        if name.startswith("_"):
            continue
        if not isinstance(cfg, dict) or "lon" not in cfg or "lat" not in cfg:
            raise ValueError(f"settings.areas.{name} 必须含 lon / lat")
        result[name] = {
            "lon": tuple(cfg["lon"]),
            "lat": tuple(cfg["lat"]),
            "name": cfg.get("name", name),
            "cities": cfg.get("cities"),
        }
    return result


def area_overrides():
    return dict(_REQUEST["area"])


def products(source):
    """settings.json 里某个数据源的产品定义表（原始配置，注册与校验在 spec）。"""
    return dict(DATA["products"].get(source) or {})


def palette_colors(name):
    """填色色板颜色：请求覆盖 > settings.json > 空列表（由代码兜底）。"""
    if name in _REQUEST["style"]["palettes"]:
        return list(_REQUEST["style"]["palettes"][name])
    cfg = (DATA["styles"].get("palettes") or {}).get(name) or {}
    return list(cfg.get("colors") or [])


def style_overrides(layer_name, source=None, product=None):
    """图层的生效样式：请求 > 产品级 > 全局配置。"""
    merged = dict(DATA["styles"]["layers"].get(layer_name) or {})
    if product and source:
        product_cfg = (DATA["products"].get(source) or {}).get(product) or {}
        merged.update((product_cfg.get("styles") or {}).get(layer_name) or {})
    merged.update(_REQUEST["style"]["layers"].get(layer_name) or {})
    if source:
        req_source = _REQUEST["style"]["sources"].get(source) or {}
        merged.update((req_source.get("layers") or {}).get(layer_name) or {})
    return merged


def effective():
    """--describe 回显当前生效配置。"""
    source_styles = {
        source: {name: style_overrides(name, source)
                 for name in sorted(_REQUEST["style"]["sources"][source].get("layers") or {})}
        for source in sorted(_REQUEST["style"]["sources"])
    }
    palette_names = sorted(
        set((DATA["styles"].get("palettes") or {}))
        | set(_REQUEST["style"]["palettes"]))
    return {
        "runtime": {**DATA["runtime"], **_REQUEST["runtime"]},
        "areas": areas(),
        "palettes": {name: palette_colors(name) for name in palette_names},
        "styles": {
            name: style_overrides(name)
            for name in sorted(set(DATA["styles"]["layers"])
                               | set(_REQUEST["style"]["layers"]))
        },
        "products": {
            source: {name: {"title": cfg["title"],
                            **({"layers": cfg["layers"]} if "layers" in cfg else {}),
                            **({"elements": cfg["elements"]} if "elements" in cfg else {})}
                     for name, cfg in sorted(items.items())}
            for source, items in sorted(DATA["products"].items())
        },
        "sourceStyles": source_styles,
    }
