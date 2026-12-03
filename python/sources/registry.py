# -*- coding: utf-8 -*-
"""数据源注册表：按 `source` 激活对应注册表，一次只有一家字段/图层/产品生效。

模块导入有缓存，所以注册表的保存/恢复放在 `core.spec.activate()`；
这里只负责找到该源的 SourceAdapter，并能逐源生成能力快照。
"""
from importlib import import_module

from core import spec

SOURCE_NAMES = ("ecmwf", "gfs")
DEFAULT_SOURCE = "ecmwf"


def load(name):
    """激活 name 的注册表并返回它的 SourceAdapter。"""
    if name not in SOURCE_NAMES:
        raise ValueError(f"未知数据源 {name!r}，可用：{list(SOURCE_NAMES)}")
    spec.activate(name)
    adapter = import_module(f"sources.{name}").ADAPTER
    if adapter.name != name:
        raise ValueError(f"数据源 {name} 的 ADAPTER.name={adapter.name!r} 不一致")
    return adapter


def describe_all(current=DEFAULT_SOURCE):
    """逐源取能力快照；最后重新激活 current，不影响随后的出图。"""
    snapshot = {}
    try:
        for name in SOURCE_NAMES:
            adapter = load(name)
            snapshot[name] = {
                "displayName": adapter.display_name,
                "pngPrefix": adapter.png_prefix,
                "resols": list(adapter.resols),
                "resolLabels": dict(adapter.resol_labels),
                "defaultResol": adapter.default_resol,
                "elements": spec.element_catalog(),
                "extra": adapter.describe_extra(),
            }
    finally:
        load(current)
    return snapshot
