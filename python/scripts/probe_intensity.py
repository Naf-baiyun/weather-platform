# -*- coding: utf-8 -*-
"""临时诊断：探测 TC BUFR 里的强度要素（风速/气压）结构与取值。用完即删。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.bootstrap  # noqa: F401,E402  统一 UTF-8 输出
import eccodes as ec  # noqa: E402

PATH = Path(__file__).resolve().parents[1] / "data" / "ecmwf" / "tc_20261118_18_enfo_tf.bufr"

with open(PATH, "rb") as f:
    msg = ec.codes_bufr_new_from_file(f)
ec.codes_set(msg, "unpack", 1)
print("stormIdentifier:", ec.codes_get(msg, "stormIdentifier"))
print("numberOfSubsets:", ec.codes_get(msg, "numberOfSubsets"))

ec.codes_release(msg)

# 单子集逐出现索引对齐表（哨兵值原样显示），一次看清对位关系
with open(PATH, "rb") as f:
    msg = ec.codes_bufr_new_from_file(f)
ec.codes_set(msg, "unpack", 1)
ec.codes_set(msg, "extractSubset", 1)
try:
    ec.codes_set(msg, "pack")
except Exception:
    ec.codes_set(msg, "pack", 0)
blob = ec.codes_get_message(msg)
ec.codes_release(msg)

TMP = PATH.parent / "_subset_probe.bufr"    # 固定文件，Windows 下不搞自动删除
TMP.write_bytes(blob)
f2 = open(TMP, "rb")
m2 = ec.codes_bufr_new_from_file(f2)
ec.codes_set(m2, "unpack", 1)


def arr(key, n):
    out = []
    for i in range(1, n + 1):
        try:
            out.append(ec.codes_get(m2, f"#{i}#{key}"))
        except Exception:
            out.append(None)
    return out


sig = arr("meteorologicalAttributeSignificance", 26)
lat = arr("latitude", 26)
lon = arr("longitude", 26)
pre = arr("pressureReducedToMeanSeaLevel", 13)
win = arr("windSpeedAt10M", 13)
tau = arr("timePeriod", 13)
print(f"{'i':>2} {'sig':>5} {'lat':>8} {'lon':>8} | {'pres':>9} {'wind':>6} {'tau':>5}")


def fmt(seq, i):
    v = seq[i] if i < len(seq) else None
    if v is None:
        return "-"
    if not isinstance(v, (int, float)):
        return "str"
    return "SENT" if abs(v) > 1e15 else f"{v:.1f}"


for i in range(26):
    print(f"{i + 1:>2} {fmt(sig, i):>5} {fmt(lat, i):>8} {fmt(lon, i):>8}"
          f" | {fmt(pre, i):>9} {fmt(win, i):>6} {fmt(tau, i):>5}")
ec.codes_release(m2)
f2.close()
