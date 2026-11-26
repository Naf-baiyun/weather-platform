# -*- coding: utf-8 -*-
"""临时探测 v5：逐子集取数组，确认轨迹点/时效对齐。用完即删。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.bootstrap  # noqa: F401

import eccodes as ec
import numpy as np

DATA = Path(__file__).resolve().parents[1] / "data" / "ecmwf"
files = sorted(DATA.glob("tc_*_tf.bufr"))
path = max(files, key=lambda p: p.stat().st_size)
print(f"检查 {path.name}")

f = open(path, "rb")
n = 0
while True:
    msg = ec.codes_bufr_new_from_file(f)
    if msg is None:
        break
    n += 1
    ec.codes_set(msg, "unpack", 1)
    subsets = ec.codes_get(msg, "numberOfSubsets")
    storm = ec.codes_get(msg, "stormIdentifier")
    if n != 1:
        continue
    print(f"=== 消息{n}: storm={storm} subsets={subsets}")
    total_lat = 0
    for s in (1, 2, 3, 51):
        lat = ec.codes_get_array(msg, f"#{s}#latitude")
        lon = ec.codes_get_array(msg, f"#{s}#longitude")
        tp = ec.codes_get_array(msg, f"#{s}#timePeriod")
        wind = ec.codes_get_array(msg, f"#{s}#windSpeedAt10M")
        pmsl = ec.codes_get_array(msg, f"#{s}#pressureReducedToMeanSeaLevel")
        member = ec.codes_get_array(msg, f"#{s}#ensembleMemberNumber")
        total_lat += lat.size
        print(f"\n  subset {s} member={member}")
        print(f"    timePeriod[{tp.size}] = {np.array2string(tp, precision=0)}")
        print(f"    lat[{lat.size}]     = {np.array2string(lat, precision=1)}")
        print(f"    lon[{lon.size}]     = {np.array2string(lon, precision=1)}")
        print(f"    wind[{wind.size}]   = {np.array2string(wind, precision=1)}")
        print(f"    pmsl[{pmsl.size}]   = {np.array2string(pmsl, precision=0)}")
    # 全子集数量求和，验证与消息级数组总长一致
    sum_lat = 0
    sum_wind = 0
    for s in range(1, subsets + 1):
        sum_lat += ec.codes_get_array(msg, f"#{s}#latitude").size
        sum_wind += ec.codes_get_array(msg, f"#{s}#windSpeedAt10M").size
    print(f"\n  全子集求和: lat={sum_lat}（消息级 1123）, wind={sum_wind}（消息级 561）")
f.close()
