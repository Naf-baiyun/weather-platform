# -*- coding: utf-8 -*-
"""小时雨强填色（ECMWF 独有的第三个降水图层）。

`tp_fill`（累积降水）与 `tp_interval_fill`（时段降水）已由
`sources.shared.common_styles` 统一定义，ECMWF 与 GFS 共用同一套色阶。

数据口径：IFS 的 tp 从起报累积到该时效，时段降水 = tp(step) − tp(step−3h)，
小时雨强 = 时段降水 / 3h，是 3h 平均雨强而非 1 小时瞬时降水。
"""
import numpy as np

from core.spec import LayerSpec, register_cmap_rebuilder, register_layer
from ..palettes import PRECIP_COLORS, PRECIP_OVER_COLOR, discrete

# 最近 3 小时平均雨强（mm/h）
RATE_LEVELS = np.array(
    [0.1, 0.3, 0.5, 1, 2, 3, 5, 8, 12, 20], dtype=float)

CMAP = discrete("precip_rate", PRECIP_COLORS)
if CMAP.N != len(RATE_LEVELS) - 1:
    raise ValueError("降水色表颜色数与雨强区间数不一致")
CMAP.set_over(PRECIP_OVER_COLOR)

register_layer(LayerSpec(
    name="tprate_fill", field="tprate", kind="contourf",
    levels=RATE_LEVELS, cmap=CMAP,
    palette="precip", colors=list(PRECIP_COLORS),
    extend="max", alpha=0.92, zorder=1,
    colorbar=True, colorbar_label="小时雨强（最近 3h 平均）（mm/h）",
    colorbar_ticks=RATE_LEVELS, label="小时雨强填色"))


def _rebuild(layer, colors):
    """产品级配色：9 档离散色 + 固定溢出色（>20 mm/h）。"""
    if len(colors) != len(RATE_LEVELS) - 1:
        raise ValueError(
            f"图层 {layer.name} 的 colors 需要 {len(RATE_LEVELS) - 1} 个，收到 {len(colors)}")
    cmap = discrete("precip_rate", colors)
    cmap.set_over(PRECIP_OVER_COLOR)
    return cmap


register_cmap_rebuilder("tprate_fill", _rebuild)
