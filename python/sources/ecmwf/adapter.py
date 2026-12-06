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
    default_resol = "0p25"    # 0.1° 数据量 4 倍、发布晚 2 小时，显式传参时才用

    # IFS open data：3 小时步长到 +144h，超过后官方改 6 小时步长（tc_track
    # 轨迹另有窗口口径，见 track.STREAM_STEPS：00/12Z +240h、06/18Z +144h）
    default_step = 24
    step_interval = 3
    max_step = 144

    def make_client(self, resol, mirror="azure"):
        return source.make_client(resol, mirror)

    def load_field(self, field, step, resol, data_root, area,
                   client, refresh, force_init, number=None):
        """加载一个字段。`number` 仅集合字段生效：members<50 时传成员号列表，
        只下载前 N 个成员；普通字段忽略该参数（SourceAdapter 接口不含它，
        仅 EC 实现扩展）。"""
        if field.data_format == "bufr":     # 台风轨迹等非格点产品
            return track.load_tracks(field, data_root, client, refresh, force_init)
        names = field.grib_names or (field.param,)
        # 集合字段只走 enfo 单字段缓存，绝不能命中 oper 的 bundle（同名 2t/tp 会串数据）
        if field.data_format == "grib" and not refresh:   # bundle 命中即纯本地读取，不下单字段
            path, init = source.find_bundle(
                data_root, field.levtype, step, resol, force_init)
            if path is not None:
                try:
                    da = source.crop(source.pick_var(path, names), area)
                    return (field.to_display(da) if field.to_display else da), init
                except (KeyError, EOFError):
                    print(f"[info] bundle 未含 {field.param} 或已损坏，回退单字段下载")
        grib, init = source.resolve_data(
            client, data_root, field, step, resol,
            refresh=refresh, force_init=force_init, number=number)
        try:
            da = source.crop(source.pick_var(grib, names), area)
        except EOFError as e:
            # 魔数检查挡不住消息截断的下载残片：坏缓存会永久毒化该时效，
            # 删掉强制重下一次（重下仍坏则照常上抛）
            print(f"[warn] {grib.name} 缓存损坏（{e}），已删除，重新下载")
            grib.unlink(missing_ok=True)
            grib, init = source.resolve_data(
                client, data_root, field, step, resol,
                refresh=True, force_init=force_init, number=number)
            da = source.crop(source.pick_var(grib, names), area)
        return (field.to_display(da) if field.to_display else da), init

    def prefetch(self, fields, step, resol, data_root, client,
                 refresh, force_init):
        """按时效合并预取（fetch_data 并发预热用）：sfc / pl 各一个 bundle。

        返回 (覆盖的字段列表, 失败的 levtype 集合)；失败层型的字段由调用方
        回退逐字段下载。兼容旧单字段缓存与出图链路——load_field 永远
        bundle 优先、单字段兜底。
        """
        groups = {}
        for f in fields:
            if f.data_format != "grib":
                continue
            g = groups.setdefault(
                f.levtype, {"params": set(), "levels": set(), "fields": []})
            g["params"].add(f.param)
            g["fields"].append(f)
            if f.levtype == "pl" and f.levelist is not None:
                g["levels"].add(f.levelist)
        covered, failed = [], set()
        for levtype, g in groups.items():
            try:
                source.resolve_bundle(
                    client, data_root, levtype, sorted(g["params"]),
                    sorted(g["levels"]), step, resol,
                    refresh=refresh, force_init=force_init)
                covered.extend(g["fields"])
            except Exception as e:
                failed.add(levtype)
                print(f"[warn] bundle {levtype} f{step:03d} 失败："
                      f"{type(e).__name__}: {e}")
        return covered, failed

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
