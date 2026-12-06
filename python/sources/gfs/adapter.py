# -*- coding: utf-8 -*-
"""GFS 适配器：GRIB2 按变量下载 + 缓存 + 裁剪。"""
from core import grib
from sources.base import SourceAdapter

from . import source


class GfsAdapter(SourceAdapter):
    name = "gfs"
    display_name = "NCEP GFS"
    png_prefix = "gfs"
    resols = ("0p25",)
    resol_labels = {"0p25": "0.25°"}
    default_resol = "0p25"

    # GFS 0.25° 官方 3 小时步长到 +384h（120h 内另有逐小时，平台暂不使用）
    default_step = 24
    step_interval = 3
    max_step = 384

    def make_client(self, resol, mirror=None):
        return source.make_client(resol)      # GFS 无镜像，mirror 参数忽略

    def load_field(self, field, step, resol, data_root, area,
                   client, refresh, force_init):
        path, init = source.resolve_grib(
            client, data_root, field, step, resol,
            refresh=refresh, force_init=force_init)
        da = grib.crop(grib.pick_var(path, field.grib_names or (field.param,)), area)
        return (field.to_display(da) if field.to_display else da), init

    def describe_extra(self):
        return {
            "channel": "NOAA GFS 0.25°：AWS S3 .idx + HTTP Range 按变量下载（不整包拉 500MB）",
            "gribLongitude": "0~360°E 升序，纬度降序",
            "precip": {
                "accumulation": "APCP 是时段累积量（kg/m²≈mm），不是从起报累积；无需差分",
                "products": {
                    "rain24": "idx 的 `0-1 day acc fcst`（0~24h 累积）",
                    "rain6h": "idx 的 `18-24 hour acc fcst`（最近 6h 累积）",
                },
                "note": "超过 24h 的时效，idx 里累积窗口描述会变，字段 selector 需同步核对",
            },
        }


ADAPTER = GfsAdapter()
