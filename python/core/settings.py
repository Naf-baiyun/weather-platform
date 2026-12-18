# -*- coding: utf-8 -*-
"""外部默认配置：config/{runtime,color,product}.json + Java 请求里的 custom_config。

分层优先级（低 → 高）：
    代码内置默认值 < product.json 产品级 < request JSON

三个文件：
    runtime.json  runtime 运行默认值 + areas 预设区域表
    color.json    palettes 全局填色色板（填色唯一外部源）
    product.json  {ecmwf:[产品], gfs:[产品]}；产品 = name/title/layers|elements/
                  styles（线色覆盖）/ showValues+values（填色格点数值）/ basin 等产品行为
                  name=英文名：请求引用与输出路径/文件名的唯一标识；
                  title=中文名：仅展示（图上标题/前端列表），不参与请求匹配与路径。

每个绘图请求都是新进程，配置每次重新读取，不需要热加载。
台风等级阈值、物理常数、数据格式协议不属于配置，仍在代码里。
"""
import json
import re
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / "config"
RUNTIME_PATH = CONFIG / "runtime.json"
COLOR_PATH = CONFIG / "color.json"
PRODUCT_PATH = CONFIG / "product.json"

_REQUEST_KEYS = frozenset({"runtime", "area", "style"})
_RUNTIME_KEYS = frozenset({
    "step", "area", "basemap", "mirror", "dpi", "gifInterval", "basin", "resol",
})
_AREA_KEYS = frozenset({"name", "cities"})

# 产品级可选行为字段（写进产品对象，供 spec/plot 读取，不进 LayerSpec）
_PRODUCT_BEHAVIOR = {
    "showValues": bool,
    "values": dict,
    "basin": str,
}


def _snake(key):
    return re.sub(r"(?<!^)(?=[A-Z])", "_", str(key)).lower()


def _read(path, label):
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise ValueError(f"{label} 不是合法 JSON：{e}") from e
    if not isinstance(payload, dict):
        raise ValueError(f"{label} 顶层必须是对象")
    return payload


# 产品英文名：请求引用与输出路径/文件名的唯一标识，必须保证路径安全
_PRODUCT_NAME = re.compile(r"^[a-z][a-z0-9_]*$")


def _load_products():
    payload = _read(PRODUCT_PATH, str(PRODUCT_PATH))
    products = {k: v for k, v in payload.items() if k != "version"}
    cleaned = {}
    for source, items in products.items():
        if source.startswith("_"):
            continue
        if not isinstance(items, list):
            raise ValueError(f"product.json.{source} 必须是数组")
        cleaned[source] = {}
        for item in items:
            if not isinstance(item, dict):
                raise ValueError(f"product.json.{source} 的元素必须是对象")
            name = item.get("name")
            if not isinstance(name, str) or not _PRODUCT_NAME.fullmatch(name):
                raise ValueError(
                    f"product.json.{source} 存在非法英文名 {name!r}："
                    "须为小写字母开头，仅含小写字母/数字/下划线")
            if name in cleaned[source]:
                raise ValueError(f"product.json.{source} 英文名重复：{name}")
            title = item.get("title")
            if not isinstance(title, str) or not title.strip():
                raise ValueError(f"product.json.{source}.{name} 缺少必填的中文标题 title")
            layers, elements = item.get("layers"), item.get("elements")
            if bool(layers) == bool(elements):
                raise ValueError(
                    f"product.json.{source}.{name} 的 layers 与 elements 必须二选一")
            for key, value in (("layers", layers), ("elements", elements)):
                if value and (not isinstance(value, list) or not value
                              or not all(isinstance(v, str) and v.strip() for v in value)):
                    raise ValueError(
                        f"product.json.{source}.{name}.{key} 必须是非空字符串数组")
            styles_cfg = item.get("styles") or {}
            if not isinstance(styles_cfg, dict) or not all(
                    isinstance(v, dict) for v in styles_cfg.values()):
                raise ValueError(
                    f"product.json.{source}.{name}.styles 必须是 {{图层名: {{字段: 值}}}}")
            entry = {
                "title": title,
                **({"layers": list(layers)} if layers else {}),
                **({"elements": list(elements)} if elements else {}),
                "styles": {k: dict(v) for k, v in styles_cfg.items()
                           if not k.startswith("_")},
            }
            for key, typ in _PRODUCT_BEHAVIOR.items():
                if key in item:
                    value = item[key]
                    if not isinstance(value, typ):
                        raise ValueError(
                            f"product.json.{source}.{name}.{key} 必须是 {typ.__name__}")
                    entry[key] = value
            cleaned[source][name] = entry
    return cleaned


def _load():
    runtime_payload = _read(RUNTIME_PATH, str(RUNTIME_PATH))
    runtime = runtime_payload.get("runtime") or {}
    areas_cfg = runtime_payload.get("areas") or {}
    if not isinstance(runtime, dict) or not isinstance(areas_cfg, dict):
        raise ValueError("runtime.json 的 runtime / areas 必须是对象")

    color_payload = _read(COLOR_PATH, str(COLOR_PATH))
    palettes = color_payload.get("palettes") or {}
    if not isinstance(palettes, dict):
        raise ValueError("color.json.palettes 必须是对象")
    for name, cfg in palettes.items():
        if name.startswith("_"):
            continue
        if not isinstance(cfg, list) or not all(isinstance(c, str) for c in cfg):
            raise ValueError(f"color.json.palettes.{name} 必须是颜色字符串数组")

    return {
        "runtime": runtime,
        "areas": areas_cfg,
        "palettes": {k: v for k, v in palettes.items() if not k.startswith("_")},
        "products": _load_products(),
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
            raise ValueError(
                f"customConfig.style.sources.{source}.layers 必须是对象")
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
    """取运行默认值：请求覆盖 > runtime.json > 代码兜底。"""
    return _REQUEST["runtime"].get(name, DATA["runtime"].get(name, default))


def runtime_overrides():
    return {_snake(k): v for k, v in _REQUEST["runtime"].items()}


def areas():
    result = {}
    for name, cfg in DATA["areas"].items():
        if name.startswith("_"):
            continue
        if not isinstance(cfg, dict) or "lon" not in cfg or "lat" not in cfg:
            raise ValueError(f"runtime.json areas.{name} 必须含 lon / lat")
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
    """某数据源的产品定义表（原始配置，注册与校验在 spec）。"""
    return dict(DATA["products"].get(source) or {})


def product(source, name):
    """单个产品定义（含 styles / showValues / values / basin 等产品级配置）。"""
    return (DATA["products"].get(source) or {}).get(name)


def palette_colors(name):
    """填色色板颜色：请求覆盖 > color.json > 空列表（由代码兜底）。"""
    if name in _REQUEST["style"]["palettes"]:
        return list(_REQUEST["style"]["palettes"][name])
    return list(DATA["palettes"].get(name) or [])


def style_overrides(layer_name, source=None, product_name=None):
    """图层的生效样式：请求 > 产品级 styles。全局线色已按引用分发到产品。"""
    merged = {}
    if product_name and source:
        cfg = (DATA["products"].get(source) or {}).get(product_name) or {}
        merged.update((cfg.get("styles") or {}).get(layer_name) or {})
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
    palette_names = sorted(set(DATA["palettes"]) | set(_REQUEST["style"]["palettes"]))
    products_out = {}
    for source, items in sorted(DATA["products"].items()):
        products_out[source] = {
            name: {k: cfg[k] for k in ("title", "layers", "elements", "styles",
                                       "showValues", "values", "basin") if k in cfg}
            for name, cfg in sorted(items.items())
        }
    return {
        "runtime": {**DATA["runtime"], **_REQUEST["runtime"]},
        "areas": areas(),
        "palettes": {name: palette_colors(name) for name in palette_names},
        "styles": {
            name: style_overrides(name)
            for name in sorted(_REQUEST["style"]["layers"])
        },
        "products": products_out,
        "sourceStyles": source_styles,
    }


# ---- 保存接口（供 plot.py --save-settings 调用）----

def _atomic_write(path, payload):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    tmp.replace(path)


def save_palette(name, colors):
    """保存单个填色色板：颜色数由调用方（plot.py）校验后传入。"""
    if not isinstance(name, str) or not name:
        raise ValueError("色板名不能为空")
    palette = _read(COLOR_PATH, str(COLOR_PATH))
    payload = palette if "palettes" not in palette else palette
    payload.setdefault("version", 1)
    payload.setdefault("palettes", {})[name] = list(colors)
    _atomic_write(COLOR_PATH, payload)


def save_product_style(source, name, layer, fields):
    """保存单个产品的单个图层样式；图层必须属于该产品配方。"""
    payload = _read(PRODUCT_PATH, str(PRODUCT_PATH))
    items = payload.get(source)
    if not isinstance(items, list):
        raise ValueError(f"product.json 不存在数据源 {source}")
    product_item = next((i for i in items if i.get("name") == name), None)
    if product_item is None:
        raise ValueError(f"product.json 不存在产品 {source}.{name}")
    layers = product_item.get("layers") or []
    elements = product_item.get("elements") or []
    allowed = set(layers) | set(elements)
    if layer not in allowed:
        raise ValueError(f"图层 {layer} 不属于产品 {source}.{name} 的配方")
    product_item.setdefault("styles", {})[layer] = dict(fields)
    _atomic_write(PRODUCT_PATH, payload)


def save_product_behavior(source, name, field, value):
    """保存产品行为字段（showValues / values / basin）。"""
    if field not in _PRODUCT_BEHAVIOR:
        raise ValueError(f"不支持的产品行为字段 {field}")
    if not isinstance(value, _PRODUCT_BEHAVIOR[field]):
        raise ValueError(f"{field} 必须是 {_PRODUCT_BEHAVIOR[field].__name__}")
    payload = _read(PRODUCT_PATH, str(PRODUCT_PATH))
    items = payload.get(source)
    if not isinstance(items, list):
        raise ValueError(f"product.json 不存在数据源 {source}")
    product_item = next((i for i in items if i.get("name") == name), None)
    if product_item is None:
        raise ValueError(f"product.json 不存在产品 {source}.{name}")
    product_item[field] = value
    _atomic_write(PRODUCT_PATH, payload)
