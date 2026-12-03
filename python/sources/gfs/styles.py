# -*- coding: utf-8 -*-
"""GFS 图层：同类型产品全部复用 `sources.shared.common_styles` 的模板。

这里只把差异字段名/文案覆盖进共享模板（mucape→cape、tp24、tp6h），
配色、色阶、levels、线型、zorder 一律不在本文件重复定义。
"""
import numpy as np
from matplotlib.colors import BoundaryNorm

from core.spec import LayerSpec, register_cmap_rebuilder, register_layer
from sources.shared.common_styles import register_common_layers
from sources.shared.palettes import (PTYPE_RATE_COLORS, PTYPE_RATE_TICKLABELS,
                                     PTYPE_RATE_TICKS, discrete)

register_common_layers(
    field_map={
        "cape_fill": "cape",
        "tp_fill": "tp24",
        "tp_contour": "tp24",
        "tp_interval_fill": "tp6h",
        "tp_interval_contour": "tp6h",
        "snow_accum_fill": "weasd",
        "snow_interval_fill": "snow_interval",
        "snow_depth_fill": "snod",
    },
    text_map={
        "cape_fill": {"colorbar_label": "CAPE（J/kg）",
                      "label": "对流有效位能填色"},
        "tp_fill": {"colorbar_label": "24 小时累积降水（mm）",
                    "label": "24 小时累积降水填色"},
        "tp_interval_fill": {"colorbar_label": "最近 6 小时降水（mm）",
                             "label": "最近 6 小时降水填色"},
    },
)

# GFS 独有：相态 × 6h 平均雨强复合填色（参考 TT 的降水相态图）。
# 复合码 = (相态-1)×12 + 档位，共 0~48（49 类）；半整数边界让整数码落在色块中心。
_PTYPE_RATE_LEVELS = np.arange(-0.5, 49.5, 1, dtype=float)
# 色标分组：每段覆盖 12 个复合码（含第 0 类无降水归入雨段起点）。
_PTYPE_RATE_GROUPS = (
    (0, 12, "雨"), (13, 24, "冻雨"), (25, 36, "冰粒"), (37, 48, "雪"),
)
register_layer(LayerSpec(
    name="ptype_rate_fill", field="ptype_rate", kind="contourf",
    levels=_PTYPE_RATE_LEVELS, cmap=discrete("ptype_rate", PTYPE_RATE_COLORS),
    norm=BoundaryNorm(_PTYPE_RATE_LEVELS, len(PTYPE_RATE_COLORS)),
    extend="neither", alpha=0.9, zorder=1, colorbar=True,
    smooth=5, cat_levels=12,  # 相态众数+强度双线性分场平滑，消除 0.25° 网格马赛克
    colorbar_label="相态 × 6h 平均雨强（mm/h）",
    colorbar_ticks=PTYPE_RATE_TICKS, colorbar_ticklabels=PTYPE_RATE_TICKLABELS,
    colorbar_groups=_PTYPE_RATE_GROUPS,
    label="降水相态×强度复合填色（雨/冻雨/冰粒/雪各 12 档）"))


def _rebuild(layer, colors):
    """产品级配色：49 类复合码逐类换色，段结构（0 无降水 + 4×12 档）不变。"""
    if len(colors) != len(PTYPE_RATE_COLORS):
        raise ValueError(
            f"图层 {layer.name} 的 colors 需要 {len(PTYPE_RATE_COLORS)} 个"
            f"（复合码逐类一色），收到 {len(colors)}")
    return discrete("ptype_rate", colors)


register_cmap_rebuilder("ptype_rate_fill", _rebuild)

