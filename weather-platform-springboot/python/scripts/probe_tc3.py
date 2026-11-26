# -*- coding: utf-8 -*-
"""临时探测 v6：一次跑完 pdbufr / eccodes 各种访问模式，定位正确读法。用完即删。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.bootstrap  # noqa: F401

import eccodes as ec

DATA = Path(__file__).resolve().parents[1] / "data" / "ecmwf"
path = max(DATA.glob("tc_*_tf.bufr"), key=lambda p: p.stat().st_size)
print(f"文件: {path.name}")

# ---------- 1. pdbufr 各种姿势 ----------
try:
    import pdbufr
    for cols in (["latitude"], ["latitude", "longitude", "timePeriod"],
                 ["number", "latitude", "longitude"]):
        try:
            df = pdbufr.read_bufr(str(path), columns=cols)
            print(f"[pdbufr] columns={cols} -> {len(df)} 行, 列={list(df.columns)}")
        except Exception as e:
            print(f"[pdbufr] columns={cols} 异常: {type(e).__name__}: {str(e)[:80]}")
except ImportError:
    print("[pdbufr] 未安装")

# ---------- 2. eccodes：消息头部信息 ----------
f = open(path, "rb")
msg = ec.codes_bufr_new_from_file(f)
ec.codes_set(msg, "unpack", 1)
print("\n[eccodes] 头部键：")
for k in ("dataCategory", "dataSubCategory", "originatingCentre",
          "masterTableNumber", "localTablesVersionNumber",
          "numberOfSubsets", "compressedData", "stormIdentifier",
          "typicalDate", "typicalTime", "messageType"):
    try:
        print(f"  {k} = {ec.codes_get(msg, k)}")
    except Exception as e:
        print(f"  {k} = <无> ({type(e).__name__})")

# ---------- 3. eccodes：目标键各种访问模式 ----------
print("\n[eccodes] 目标键访问模式对比：")
for key in ("latitude", "longitude", "timePeriod", "ensembleMemberNumber",
            "windSpeedAt10M", "pressureReducedToMeanSeaLevel"):
    try:
        size = ec.codes_get_size(msg, key)
    except Exception:
        size = -1
    try:
        arr = ec.codes_get_array(msg, key)
        head = " ".join(f"{v:.1f}" for v in arr[:8])
        info = f"array[{arr.size}] = {head}"
    except Exception as e:
        info = f"array 异常: {type(e).__name__}"
    sub_info = ""
    try:
        s1 = ec.codes_get_array(msg, f"#1#{key}")
        sub_info = f"#1#={list(s1)[:6] if s1.size <= 6 else f'{s1.size}个'}"
    except Exception as e:
        sub_info = f"#1# 异常: {type(e).__name__}"
    print(f"  {key}: size={size} {info} | {sub_info}")

# ---------- 4. 全键迭代器（跳过重复，找数据段键名） ----------
print("\n[eccodes] 全键迭代（跳重复，打印含目标名的键）：")
it = ec.codes_keys_iterator_new(msg, ec.CODES_KEYS_ITERATOR_SKIP_DUPLICATES)
count = 0
while ec.codes_keys_iterator_next(it):
    name = ec.codes_keys_iterator_get_name(it)
    if "/" not in name and not name.startswith(("edition", "master", "centre",
            "originating", "subCentre", "typical", "local", "identifying",
            "category", "message", "version", "table", "unexpanded",
            "satellite", "instrument", "subset", "short", "conventions",
            "international", "coded", "process", "observed", "rotation",
            "timeSignificance", "dataRepresentation", "associated")):
        count += 1
        if count <= 40:
            try:
                v = ec.codes_get(msg, name)
                print(f"  {name} = {v}")
            except Exception:
                print(f"  {name} = <array>")
f.close()
print("\n完成")
