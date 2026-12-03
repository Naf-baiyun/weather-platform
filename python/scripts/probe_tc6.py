# -*- coding: utf-8 -*-
"""临时探测 v10：单消息原始写 + pdbufr 过滤器测试。用完即删。"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.bootstrap  # noqa: F401

import eccodes as ec
import pdbufr

DATA = Path(__file__).resolve().parents[1] / "data" / "ecmwf"
path = max(DATA.glob("tc_*_tf.bufr"), key=lambda p: p.stat().st_size)
COLS_MIN = ["latitude", "longitude", "timePeriod"]
COLS_FULL = ["ensembleMemberNumber", "timePeriod", "latitude", "longitude",
             "windSpeedAt10M", "pressureReducedToMeanSeaLevel"]

with tempfile.TemporaryDirectory() as tmp:
    # ---------- A. 原始写（不 unpack）单消息 ----------
    f = open(path, "rb")
    msg = ec.codes_bufr_new_from_file(f)
    single = Path(tmp) / "raw.bufr"
    with open(single, "wb") as out:
        ec.codes_write(msg, out)
    for cols, tag in ((COLS_MIN, "极简列"), (COLS_FULL, "全列")):
        df = pdbufr.read_bufr(str(single), columns=cols)
        print(f"[A 原始写单消息+{tag}] 行数={len(df)}")
        if len(df):
            print(df.head(6).to_string())
            print("  各成员点数:", df.groupby(df.columns[0]).size().head(3).to_dict()
                  if "ensembleMemberNumber" in df.columns else "无成员列")
    f.close()

    # ---------- B. 整文件 + stormIdentifier 过滤器 ----------
    for cols, tag in ((COLS_MIN, "极简列"), (COLS_FULL, "全列")):
        try:
            df = pdbufr.read_bufr(str(path), columns=cols,
                                  filters={"stormIdentifier": "70W"})
            print(f"[B 过滤器70W+{tag}] 行数={len(df)}")
            if len(df):
                print(df.head(4).to_string())
                if "ensembleMemberNumber" in df.columns:
                    print("  成员数:", df["ensembleMemberNumber"].nunique())
        except Exception as e:
            print(f"[B 过滤器70W+{tag}] 异常: {type(e).__name__}: {str(e)[:90]}")
