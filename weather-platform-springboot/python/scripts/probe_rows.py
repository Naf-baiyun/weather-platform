# -*- coding: utf-8 -*-
"""临时诊断：dump pdbufr 的真实行序，定位成员切分问题。用完即删。"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.bootstrap  # noqa: F401

import eccodes as ec
import pandas as pd
import pdbufr

DATA = Path(__file__).resolve().parents[1] / "data" / "ecmwf"
path = max(DATA.glob("tc_*_tf.bufr"), key=lambda p: p.stat().st_size)
print(f"文件: {path.name}")

COLS = ["latitude", "longitude", "timePeriod"]
f = open(path, "rb")
n = 0
targets = {}
with tempfile.TemporaryDirectory() as tmp:
    while True:
        msg = ec.codes_bufr_new_from_file(f)
        if msg is None:
            break
        n += 1
        ec.codes_set(msg, "unpack", 1)
        storm = str(ec.codes_get(msg, "stormIdentifier")).strip()
        nsub = int(ec.codes_get(msg, "numberOfSubsets"))
        if storm in ("05B", "70W", "71W") or n <= 2:
            sizes = []
            for s in range(1, nsub + 1):
                try:
                    sizes.append(ec.codes_get_size(msg, f"#{s}#latitude"))
                except Exception:
                    sizes.append(-1)
            single = Path(tmp) / f"m{n}.bufr"
            with open(single, "wb") as out:
                out.write(ec.codes_get_message(msg))
            df = pdbufr.read_bufr(str(single), columns=COLS)
            targets[storm] = (nsub, df, sizes)
    f.close()

for storm, (nsub, df, sizes) in targets.items():
    print(f"\n===== {storm}: 子集数={nsub}, pdbufr 行数={len(df)} =====")
    print(f"eccodes 每子集 latitude 次数：{sizes[:12]}... 总和={sum(sizes)}")
    print(df.head(30).to_string())
    print("... 后 6 行：")
    print(df.tail(6).to_string())
    groups, current, last = [], [], None
    for tau in df["timePeriod"]:
        if pd.isna(tau):
            continue
        t = int(tau)
        if last is not None and t <= last:
            groups.append(current)
            current = []
        current.append(t)
        last = t
    if current:
        groups.append(current)
    print(f"时效重置切分：{len(groups)} 组；前 6 组 tau 序列：")
    for g in groups[:6]:
        print("  ", g[:26])
