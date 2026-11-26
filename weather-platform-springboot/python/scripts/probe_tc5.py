# -*- coding: utf-8 -*-
"""临时探测 v9：pdbufr 行为系统验证。用完即删。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.bootstrap  # noqa: F401

import eccodes as ec
import pandas as pd
import pdbufr

DATA = Path(__file__).resolve().parents[1] / "data" / "ecmwf"
path = max(DATA.glob("tc_*_tf.bufr"), key=lambda p: p.stat().st_size)
pstr = str(path)

# 1. 逐列单独读，看哪些列可用
for col in ("latitude", "longitude", "timePeriod", "windSpeedAt10M",
            "pressureReducedToMeanSeaLevel", "ensembleMemberNumber"):
    try:
        df = pdbufr.read_bufr(pstr, columns=[col])
        print(f"[列单独读] {col}: {len(df)} 行")
    except Exception as e:
        print(f"[列单独读] {col}: 异常 {type(e).__name__}: {str(e)[:60]}")

# 2. 整文件三列读 + 每消息 eccodes 元数据对照
df = pdbufr.read_bufr(pstr, columns=["latitude", "longitude", "timePeriod"])
print(f"\n[三列读] 行数={len(df)}, 列={list(df.columns)}")
print("timePeriod 非空行:", df["timePeriod"].notna().sum(),
      " lat 非空行:", df["latitude"].notna().sum())

f = open(path, "rb")
n = 0
meta = []
while True:
    msg = ec.codes_bufr_new_from_file(f)
    if msg is None:
        break
    n += 1
    ec.codes_set(msg, "unpack", 1)
    meta.append((ec.codes_get(msg, "stormIdentifier"),
                 ec.codes_get_size(msg, "latitude"),
                 ec.codes_get_size(msg, "timePeriod"),
                 ec.codes_get_size(msg, "windSpeedAt10M")))
f.close()
print(f"\n[消息元数据] 共 {n} 条消息（storm, latSize, tpSize, windSize）:")
for m in meta[:10]:
    print("  ", m)
print("   ...")
lat_sum = sum(m[1] for m in meta)
print(f"latSize 总和={lat_sum}  vs df 行数={len(df)}")
