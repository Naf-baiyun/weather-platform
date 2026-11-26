# -*- coding: utf-8 -*-
"""临时探测脚本 v2：快速失败，多候选日期拉 EC tc 轨迹 BUFR。用完即删。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.bootstrap  # noqa: F401

from ecmwf.opendata import Client
import eccodes as ec

DATA = Path(__file__).resolve().parents[1] / "data" / "ecmwf"
DATA.mkdir(parents=True, exist_ok=True)

# (date, time, stream, step)  近几天的所有发布窗口 + 20261117/16（缓存过的日期）+ 示例历史日期
ATTEMPTS = []
for date in (20261119, 20261118, 20261117, 20261116):
    for time, step in ((12, 240), (0, 240), (18, 144), (6, 144)):
        ATTEMPTS.append((date, time, "enfo", step))
ATTEMPTS += [
    (20261119, 12, "oper", 240),
    (20261119, 0, "oper", 240),
    (20250228, 0, "enfo", 240),
    (20250228, 0, "oper", 240),
]

client = Client(source="ecmwf", maximum_retries=1, retry_after=1)
path = None
for date, time, stream, step in ATTEMPTS:
    target = DATA / f"tc_{date}_{time:02d}_{stream}_tf.bufr"
    if target.exists() and target.stat().st_size > 256:
        path = target
        print(f"[cache] {target.name}")
        break
    try:
        client.retrieve(date=date, time=time, stream=stream, type="tf",
                        levtype="sfc", param="tc", step=step, model="ifs",
                        target=str(target))
        if target.stat().st_size > 256:
            print(f"[ok] 下载 {target.name}（{target.stat().st_size} bytes）")
            path = target
            break
        target.unlink(missing_ok=True)
        print(f"[skip] {date} {time:02d} {stream}: 下载为空")
    except Exception as e:
        target.unlink(missing_ok=True)
        print(f"[skip] {date} {time:02d} {stream}: {type(e).__name__}: {str(e)[:110]}")

if path is None:
    print("RESULT=none  全部候选时次都无轨迹数据")
    sys.exit(0)

print(f"\n===== 解码结构：{path.name} =====")
f = open(path, "rb")
n_msg = 0
while True:
    msg = ec.codes_bufr_new_from_file(f)
    if msg is None:
        break
    n_msg += 1
    ec.codes_set(msg, "unpack", 1)
    subsets = ec.codes_get(msg, "numberOfSubsets")
    print(f"\n--- 消息 {n_msg}: numberOfSubsets={subsets}")
    if n_msg == 1:
        it = ec.codes_keys_iterator_new(msg)
        keys = []
        while ec.codes_keys_iterator_next(it):
            keys.append(ec.codes_keys_iterator_get_name(it))
        print("keys:", keys[:150])
    for s in range(1, min(subsets, 3) + 1):
        vals = {}
        for key in ("stormIdentifier", "stormName", "ensembleMemberNumber",
                    "latitude", "longitude", "pressureReducedToMeanSeaLevel",
                    "windSpeedAt10M", "stepRange", "shortTime", "timePeriod"):
            try:
                vals[key] = ec.codes_get(msg, f"#{s}#{key}")
            except Exception:
                try:
                    vals[key] = ec.codes_get(msg, key)
                except Exception:
                    pass
        print(f"  subset {s}: {vals}")
f.close()
print(f"\nRESULT=ok  消息数={n_msg}")
