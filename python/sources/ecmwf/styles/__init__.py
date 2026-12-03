# -*- coding: utf-8 -*-
"""自动导入本目录的 ECMWF 独有样式脚本；同类型图层统一从共享模板注册。

新增 ECMWF 独有要素：直接放一个 .py 进来即可，无需改这里或公共引擎。
如果新增的是「两家模式都有的同类型产品」，请改 sources/shared/common_styles.py，
不要在任一数据源里另写一套配色。
"""
from importlib import import_module
from pathlib import Path

from sources.shared.common_styles import register_common_layers

for _path in sorted(Path(__file__).parent.glob("*.py")):
    if _path.stem != "__init__":
        import_module(f"{__package__}.{_path.stem}")

# ECMWF 用共享模板的默认字段名与文案；GFS 在自己的 styles.py 里覆盖差异。
# 唯一口径差异：EC 的 sd 是「雪深水当量」，GFS 的 SNOD 是真实深度，文案各自说明
register_common_layers(text_map={
    "snow_depth_fill": {"label": "积雪深度水当量填色",
                        "colorbar_label": "积雪深度水当量（mm）"},
})
