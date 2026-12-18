# -*- coding: utf-8 -*-
"""统一路径：数据缓存与出图结果都按数据源分子目录。

出图路径规则由 config/paths.json 单一维护，Python 与 Java 都读它：
    dirTemplate   → output/{source}/{initDate}/{initHour}z/{area}/{product}
    pngTemplate   → {prefix}_{initDate}_{initHour}UTC_{forecastStep}_{product}_{area}_{resol}.png
    spanTemplate  → 时效段变体 f024-f168（单站集合/剖面）
    gifTemplate   → 同上但 .gif

token 由调用方按语义生成（initDate=8 位、initHour=2 位、forecastStep=f%03d），
两端都只做占位符替换，不解析格式串；新增/改路径规则只改 paths.json。
"""
import json
from pathlib import Path

PYTHON_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PYTHON_ROOT / "config" / "paths.json"


def _load():
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"缺少路径配置 {CONFIG_PATH}")
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
    for key in ("dirTemplate", "pngTemplate", "spanTemplate", "gifTemplate"):
        if not isinstance(cfg.get(key), str) or "{" not in cfg[key]:
            raise ValueError(f"paths.json.{key} 必须是含占位符的模板字符串")
    return cfg


CONFIG = _load()

# 预览模式：临时开关，出图到 previewRoot（隔离正式出图，避免污染时效小圈状态）
_PREVIEW = False


def set_preview(enabled=True):
    global _PREVIEW
    _PREVIEW = bool(enabled)


def is_preview():
    return _PREVIEW


def current_root():
    return CONFIG.get("previewRoot", CONFIG["root"]) if _PREVIEW else CONFIG["root"]


def prefix_of(source="ecmwf", default="ifs"):
    """数据源 → 文件名前缀（ecmwf=ifs / gfs=gfs）。"""
    return (CONFIG.get("prefixBySource") or {}).get(source, default)


def _render(template, tokens):
    out = template
    for key, value in tokens.items():
        out = out.replace("{" + key + "}", str(value))
    return out


def _tokens(source, date, hour, area, product, prefix=None):
    return {
        "root": current_root(),
        "source": source,
        "initDate": f"{date:%Y%m%d}",
        "initHour": f"{hour:02d}",
        "area": area,
        "product": product,
        "prefix": prefix if prefix is not None else prefix_of(source),
    }


def data_dir(source="ecmwf"):
    # 只算路径不建目录：缓存查找是 glob 式的（目录不存在返回空），
    # 真正落盘时由下载层 mkdir——离线/失效请求不会留下空目录
    return PYTHON_ROOT / "data" / source


def output_dir(source="ecmwf"):
    path = PYTHON_ROOT / current_root() / source
    path.mkdir(parents=True, exist_ok=True)
    return path


def product_output_dir(source, date, hour, area, product):
    """出图结果目录：按 dirTemplate 渲染（默认五级）。"""
    rel = _render(CONFIG["dirTemplate"], _tokens(source, date, hour, area, product))
    path = PYTHON_ROOT / rel
    path.mkdir(parents=True, exist_ok=True)
    return path


def png_name(date, hour, step, product, area, resol, prefix="ifs"):
    """单时效 PNG 文件名；prefix 由调用方传适配器前缀。"""
    tokens = _tokens("", date, hour, area, product, prefix=prefix)
    tokens.update({"forecastStep": f"f{step:03d}", "resol": resol})
    return _render(CONFIG["pngTemplate"], tokens)


def span_name(date, hour, first_step, last_step, product, area, resol, prefix="ifs"):
    """时效段 PNG 文件名（单站集合/剖面：f024-f168）。"""
    tokens = _tokens("", date, hour, area, product, prefix=prefix)
    tokens.update({
        "forecastStep": f"f{first_step:03d}",
        "forecastStepEnd": f"f{last_step:03d}",
        "resol": resol,
    })
    return _render(CONFIG["spanTemplate"], tokens)


def gif_name(date, hour, first_step, last_step, product, area, resol, prefix="ifs"):
    """多时效 GIF 动画命名：时效段替换单时效位，扩展名 gif。"""
    tokens = _tokens("", date, hour, area, product, prefix=prefix)
    tokens.update({
        "forecastStep": f"f{first_step:03d}",
        "forecastStepEnd": f"f{last_step:03d}",
        "resol": resol,
    })
    return _render(CONFIG["gifTemplate"], tokens)
