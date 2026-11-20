# -*- coding: utf-8 -*-
"""热带气旋集合轨迹图层：绘制方式见 core/render.py 的 _draw_tc_track。"""
from core.spec import LayerSpec, register_layer

register_layer(LayerSpec(
    name="tc_track", field="tc_track", kind="tc_track",
    zorder=7, colorbar=False,
    label="热带气旋集合轨迹"))
