# -*- coding: utf-8 -*-
"""GFS 图层：同类型产品全部复用 `sources.shared.common_styles` 的模板。

这里只把差异字段名/文案覆盖进共享模板（mucape→cape、tp24、tp6h），
配色、色阶、levels、线型、zorder 一律不在本文件重复定义。
"""
from sources.shared.common_styles import register_common_layers

register_common_layers(
    field_map={
        "cape_fill": "cape",
        "tp_fill": "tp24",
        "tp_contour": "tp24",
        "tp_interval_fill": "tp6h",
        "tp_interval_contour": "tp6h",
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
