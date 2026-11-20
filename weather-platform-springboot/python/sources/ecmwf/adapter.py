# -*- coding: utf-8 -*-
"""ECMWF 适配器：把原来的取数四步包成 SourceAdapter 接口。"""
from sources.base import SourceAdapter

from . import source, track
from .fields import PRECIP_WINDOW_HOURS


class EcmwfAdapter(SourceAdapter):
    name = "ecmwf"
    display_name = "ECMWF IFS"
    png_prefix = "ifs"
    resols = ("0p1", "0p25")
    resol_labels = {"0p1": "0.1°", "0p25": "0.25°"}
    default_resol = "0p1"

    def make_client(self, resol):
        return source.make_client(resol)

    def load_field(self, field, step, resol, data_root, area,
                   client, refresh, force_init):
        if field.data_format == "bufr":     # 台风轨迹等非格点产品
            return track.load_tracks(field, data_root, client, refresh, force_init)
        grib, init = source.resolve_data(
            client, data_root, field, step, resol,
            refresh=refresh, force_init=force_init)
        da = source.crop(source.pick_var(grib, field.grib_names or (field.param,)), area)
        return (field.to_display(da) if field.to_display else da), init

    def describe_extra(self):
        return {
            "precip": {
                "accumulation": "tp 为 stepType=accum / startStep=0，即从起报累积到该时效（mm）",
                "intervalHours": PRECIP_WINDOW_HOURS,
                "interval": f"时段降水 = tp(step) − tp(step−{PRECIP_WINDOW_HOURS}h)，负值截为 0（mm）",
                "hourly": f"小时雨强 = 时段降水 / {PRECIP_WINDOW_HOURS}（mm/h，非 1 小时瞬时降水）",
                "availableSteps": "IFS 开放数据累积量按 3 小时步长提供",
            },
            "channel": "ECMWF Open Data（ecmwf.opendata.Client，GRIB2）",
            "gribLongitude": "0~360°E，纬度降序",
        }


ADAPTER = EcmwfAdapter()
