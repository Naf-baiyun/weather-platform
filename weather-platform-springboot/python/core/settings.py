# -*- coding: utf-8 -*-
"""外部默认配置：python/config/settings.yaml + Java 请求里的 custom_config。

分层优先级（低 → 高）：
    代码内置默认值 < settings.yaml < CLI 参数 < request JSON

每个绘图请求都是新进程，因此配置每次都会重新读取，不需要热加载。
台风等级阈值、物理常数、数据格式协议不属于配置，仍在代码里。
"""
import re
from pathlib import Path

import yaml

SETTINGS_PATH = Path(__file__).resolve().parents[1] / "config" / "settings.yaml"

_SECTIONS = frozenset({"runtime", "areas", "styles"})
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


def _load():
    if not SETTINGS_PATH.exists():
        return {"runtime": {}, "areas": {},
                "styles": {"layers": {}, "sources": {}}}
    payload = yaml.safe_load(SETTINGS_PATH.read_text(encoding="utf-8-sig"))
    if not isinstance(payload, dict):
        raise ValueError(f"{SETTINGS_PATH} 顶层必须是对象")
    # YAML 用 # 注释；_ 开头的键也兼容为说明，读取时忽略。
    payload = {k: v for k, v in payload.items() if not k.startswith("_")}
    unknown = set(payload) - _SECTIONS
    if unknown:
        raise ValueError(f"{SETTINGS_PATH} 含未知配置段 {sorted(unknown)}")
    styles = payload.get("styles") or {}
    if not isinstance(styles, dict):
        raise ValueError("settings.styles 必须是对象")
    layers = styles.get("layers") or {}
    if not isinstance(layers, dict):
        raise ValueError("settings.styles.layers 必须是对象")
    sources = styles.get("sources") or {}
    if not isinstance(sources, dict):
        raise ValueError("settings.styles.sources 必须是对象")
    cleaned_sources = {}
    for source, cfg in sources.items():
        if source.startswith("_"):
            continue
        source_layers = cfg.get("layers") if isinstance(cfg, dict) else None
        if not isinstance(source_layers, dict):
            raise ValueError(f"settings.styles.sources.{source}.layers 必须是对象")
        cleaned_sources[source] = {"layers": _clean_layers(source_layers)}
    palettes = styles.get("palettes") or {}
    if not isinstance(palettes, dict):
        raise ValueError("settings.styles.palettes 必须是对象")
    for name, cfg in palettes.items():
        if not isinstance(cfg, dict) or not isinstance(cfg.get("colors"), list):
            raise ValueError(f"settings.styles.palettes.{name}.colors 必须是数组")
    return {
        "runtime": payload.get("runtime") or {},
        "areas": payload.get("areas") or {},
        "styles": {"layers": _clean_layers(layers), "sources": cleaned_sources,
                   "palettes": palettes},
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
    """取运行默认值：请求覆盖 > settings.yaml > 代码兜底。"""
    return _REQUEST["runtime"].get(name, DATA["runtime"].get(name, default))


def runtime_overrides():
    """给 build_request 用：把请求覆盖转成 CLI 参数用的 snake_case 键。"""
    return {_snake(k): v for k, v in _REQUEST["runtime"].items()}


def areas():
    """预设区域表；lon/lat 统一成 tuple，避免 JSON 数组和原代码语义不一致。"""
    result = {}
    for name, cfg in DATA["areas"].items():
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


def palette_colors(name):
    """填色色板颜色：请求覆盖 > settings.yaml > 空列表（由代码兜底）。"""
    if name in _REQUEST["style"]["palettes"]:
        return list(_REQUEST["style"]["palettes"][name])
    cfg = (DATA["styles"].get("palettes") or {}).get(name) or {}
    return list(cfg.get("colors") or [])


def style_overrides(layer_name, source=None):
    """图层的生效样式：请求 > 数据源专属 > 全局配置。"""
    merged = dict(DATA["styles"]["layers"].get(layer_name) or {})
    if source:
        source_cfg = DATA["styles"]["sources"].get(source) or {}
        merged.update((source_cfg.get("layers") or {}).get(layer_name) or {})
    merged.update(_REQUEST["style"]["layers"].get(layer_name) or {})
    if source:
        req_source = _REQUEST["style"]["sources"].get(source) or {}
        merged.update((req_source.get("layers") or {}).get(layer_name) or {})
    return merged


def effective():
    """--describe 回显当前生效配置。"""
    sources = sorted(set(DATA["styles"]["sources"]) | set(_REQUEST["style"]["sources"]))
    source_styles = {}
    for source in sources:
        base = DATA["styles"]["sources"].get(source) or {}
        request = _REQUEST["style"]["sources"].get(source) or {}
        names = set((base.get("layers") or {})) | set((request.get("layers") or {}))
        source_styles[source] = {
            name: style_overrides(name, source) for name in sorted(names)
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
        "sourceStyles": source_styles,
    }
