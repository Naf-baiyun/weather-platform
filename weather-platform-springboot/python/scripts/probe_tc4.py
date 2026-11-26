# -*- coding: utf-8 -*-
"""临时探测 v8：逐消息导出临时文件 + pdbufr 解析。用完即删。"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.bootstrap  # noqa: F401

import eccodes as ec
import pdbufr

DATA = Path(__file__).resolve().parents[1] / "data" / "ecmwf"
path = max(DATA.glob("tc_*_tf.bufr"), key=lambda p: p.stat().st_size)
COLS = ["ensembleMemberNumber", "timePeriod", "latitude", "longitude",
        "windSpeedAt10M", "pressureReducedToMeanSeaLevel"]

f = open(path, "rb")
n = 0
with tempfile.TemporaryDirectory() as tmp:
    while True:
        msg = ec.codes_bufr_new_from_file(f)
        if msg is None:
            break
        n += 1
        ec.codes_set(msg, "unpack", 1)
        if n != 1:
            continue
        storm = ec.codes_get(msg, "stormIdentifier")
        single = Path(tmp) / "m1.bufr"
        with open(single, "wb") as out:
            ec.codes_write(msg, out)
        df = pdbufr.read_bufr(str(single), columns=COLS)
        print(f"消息{n} storm={storm} 行数={len(df)} 列={list(df.columns)}")
        print(df.head(24).to_string())
        print("\n各成员轨迹点数（前 5）：")
        g = df.groupby("ensembleMemberNumber").size()
        print(g.head(5).to_string(), f"... 共 {len(g)} 个成员")
        m1 = df[df["ensembleMemberNumber"] == 1]
        print(f"\n成员1: tau={sorted(m1['timePeriod'].dropna().astype(int).tolist())}")
        break
f.close()
