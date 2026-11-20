# -*- coding: utf-8 -*-
"""ECMWF 热带气旋轨迹：下载缓存 + BUFR 解析 → spec.TrackCollection。

数据源：ECMWF Open Data 的 tc 轨迹产品（param=tc, type=tf，BUFR 格式）
- stream=enfo：ENS 51 成员集合轨迹（00/12UTC 起报 +240h，06/18UTC +144h）
- stream=oper：确定性轨迹
- 只在有活跃台风时发布：全球无台风时 retrieve 404

实测结构（2026-11-18 18UTC enfo）：
- 每条 BUFR 消息 = 一个风暴（stormIdentifier 为消息头键，如 05B/70W，
  尾部字母是 ATCF 洋区：W=西北太平洋 L=北大西洋 E=东太平洋 S=南印度洋 P=南太平洋）
- 压缩 BUFR：子集 = 集合成员（ensembleMemberNumber 1..51），成员内按 6h
  时效展开轨迹点；某些成员/时效缺测
- 解析走 pdbufr（ECMWF 官方 BUFR→pandas 工具）：只认数据段元素，列传
  latitude/longitude/timePeriod；stormIdentifier 从消息头读
- 强度（中心气压/最大风速）pdbufr 对不上（返回 0 行），改用 eccodes 逐子集
  extractSubset 拆包提取：每记录 = 中心(sig=1)+辅助(sig=3)位置 + 1 气压 +
  1 风速 + 风圈 + 1 时效，气压/风速与时效按出现序一一对应（气压比时效多 1
  个，属于无时效的末记录，丢弃）；取证脚本 scripts/probe_intensity.py
"""
import datetime as dt
import tempfile
from pathlib import Path

import core.bootstrap  # noqa: F401  统一 UTF-8 输出

import eccodes as ec
import pandas as pd
import pdbufr

from core import spec

STREAMS = ("enfo", "oper")
# 各发布窗口的最大时效（小时）：00/12 起报 240h，06/18 起报 144h
STREAM_STEPS = {0: 240, 12: 240, 6: 144, 18: 144}
MIN_BUFR_BYTES = 256          # 小于该值的残片视为无效


def _candidate_inits(now_utc):
    """按发布窗口枚举候选起报时次：最新的在前，最多回退 3 天。"""
    out = []
    for days in range(4):
        day = now_utc.date() - dt.timedelta(days=days)
        for hour in (12, 0, 18, 6):
            out.append((day, hour))
    return out


def fetch_tc_bufr(data_root, stream="enfo", force_init=None, refresh=False,
                  client=None):
    """下载/命中缓存的 tc 轨迹 BUFR。

    client=None（离线）时只用本地缓存，不联网。
    返回 (文件路径, (date, hour))；无可用数据时返回 (None, None)。
    """
    if stream not in STREAMS:
        raise ValueError(f"stream 只支持 {STREAMS}，收到 {stream!r}")
    cache_dir = Path(data_root)
    cache_dir.mkdir(parents=True, exist_ok=True)
    candidates = _candidate_inits(dt.datetime.now(dt.timezone.utc))
    if force_init is not None:
        candidates = [c for c in candidates if c == force_init]
    for day, hour in candidates:
        path = cache_dir / f"tc_{day:%Y%m%d}_{hour:02d}_{stream}_tf.bufr"
        if path.exists() and path.stat().st_size > MIN_BUFR_BYTES and not refresh:
            return path, (day, hour)
        if client is None:          # 离线：只用缓存
            continue
        try:
            client.retrieve(date=int(f"{day:%Y%m%d}"), time=hour, stream=stream,
                            type="tf", levtype="sfc", param="tc",
                            step=STREAM_STEPS[hour], model="ifs", target=str(path))
            if path.stat().st_size > MIN_BUFR_BYTES:
                return path, (day, hour)
            path.unlink(missing_ok=True)        # 下载为空残片
        except Exception:
            path.unlink(missing_ok=True)        # 404（该时次无台风）等失败，残片清理
    return None, None


def load_tracks(field, data_root, client, refresh, force_init):
    """适配器分发的 BUFR 取数入口：返回 (spec.TrackCollection, init)。"""
    stream = field.selector[0] if field.selector else "enfo"
    path, init = fetch_tc_bufr(data_root, stream=stream, force_init=force_init,
                               refresh=refresh, client=client)
    if path is None:
        print("[track] 无可用轨迹数据（全球无活跃台风或无本地缓存）")
        return spec.TrackCollection(stream=stream, status="no_active_tc"), None
    collection = parse_tc_bufr(path, stream=stream)
    print(f"[track] {path.name}: {len(collection.storms)} 个风暴")
    return collection, init


def parse_tc_bufr(path, stream=None):
    """BUFR → spec.TrackCollection（全部风暴，洋区过滤由调用方做）。"""
    path = Path(path)
    if stream is None:
        stream = ("enfo" if "_enfo_" in path.name
                  else "oper" if "_oper_" in path.name else "enfo")
    storms = []
    with open(path, "rb") as f, tempfile.TemporaryDirectory() as tmp:
        idx = 0
        while True:
            msg = ec.codes_bufr_new_from_file(f)
            if msg is None:
                break
            idx += 1
            try:
                storm = _parse_message(msg, Path(tmp) / f"m{idx}.bufr", src_path=path)
                if storm is not None:
                    storms.append(storm)
            finally:
                ec.codes_release(msg)
    return spec.TrackCollection(stream=stream, status="ok", storms=tuple(storms))


def _rows_to_points(df):
    """DataFrame 行 → TrackPoint 序列。

    缺测有两种形态都要拦：pandas 的 NaN，以及 BUFR 的 -1e+100 哨兵值——
    后者会以合法浮点穿透到轨迹里，把出图包围盒撑爆成全球范围。
    另按物理约束兜底：纬度 [-90, 90]，经度 [0, 360]（ECMWF 经度约定）。
    """
    pts = []
    for tau, lat, lon in zip(df["timePeriod"], df["latitude"], df["longitude"]):
        if pd.isna(tau) or pd.isna(lat) or pd.isna(lon):
            continue
        if abs(tau) > 1e15 or abs(lat) > 1e15 or abs(lon) > 1e15:
            continue
        lat, lon = float(lat), float(lon)
        if not (-90.0 <= lat <= 90.0) or not (0.0 <= lon <= 360.0):
            continue
        pts.append(spec.TrackPoint(tau=int(tau), lat=lat, lon=lon))
    return pts


def _subset_intensity(src_path, subset):
    """从源 BUFR 文件拆出第 subset 个子集，返回 {tau: (气压 hPa, 风速 m/s)}。

    实测结构（05B / 2026-11-18 enfo，见 scripts/probe_intensity.py）：
    每记录 = 中心(sig=1)+辅助(sig=3)两个位置组 + 1 个气压 + 1 个风速 +
    风圈 + 1 个时效，首记录额外带一个 sig=4 位置组。气压/风速与时效按
    出现序一一对应；气压比时效多 1 个（无时效的末记录），对不上即丢弃。
    缺测为 BUFR 哨兵值（约 -1e+100）。本绑定没有 codes_bufr_clone，
    从源文件重开句柄做 extractSubset+pack 后直接读数组（源文件是持久
    缓存，从不删除，避开 Windows 下临时文件句柄锁问题）。
    """
    with open(src_path, "rb") as f:
        h = ec.codes_bufr_new_from_file(f)
    try:
        ec.codes_set(h, "unpack", 1)
        ec.codes_set(h, "extractSubset", subset)
        try:
            ec.codes_set(h, "pack")
        except Exception:
            ec.codes_set(h, "pack", 0)
        ec.codes_set(h, "unpack", 1)     # pack 会清掉解包标记，重开
        taus = ec.codes_get_array(h, "timePeriod")
        pres = ec.codes_get_array(h, "pressureReducedToMeanSeaLevel")
        wind = ec.codes_get_array(h, "windSpeedAt10M")
    finally:
        ec.codes_release(h)
    out = {}
    for k in range(min(len(taus), len(pres), len(wind))):
        t, p, w = float(taus[k]), float(pres[k]), float(wind[k])
        if abs(t) > 1e15 or abs(p) > 1e15 or abs(w) > 1e15:
            continue
        if not 0 <= t <= 336:
            continue
        out[int(t)] = (p / 100.0, w)     # Pa → hPa
    return out


def _parse_message(msg, tmp_path, src_path=None):
    """一条消息 = 一个风暴。行序 = 成员优先、时效递增。

    成员边界检测：时效出现「不递增」（tau <= 上一行）即为下一个成员开始——
    每个成员的轨迹按时间升序，下一个成员从最小时效重新开始。
    集合平均按 tau 全局分组计算，成员号即使偶有偏差也不影响均值轨迹。
    缺测行（lat/lon/tau 为 NaN）参与边界判定但不出点。
    """
    ec.codes_set(msg, "unpack", 1)
    storm_id = str(ec.codes_get(msg, "stormIdentifier")).strip()
    nsub = int(ec.codes_get(msg, "numberOfSubsets"))
    try:
        member_ids = [int(v) for v in ec.codes_get_array(msg, "ensembleMemberNumber")]
    except Exception:
        member_ids = []
    if len(member_ids) != nsub:
        member_ids = list(range(1, nsub + 1)) if nsub > 1 else [0]

    blob = ec.codes_get_message(msg)            # 原始字节，不重编码
    tmp_path.write_bytes(blob)
    df = pdbufr.read_bufr(str(tmp_path),
                          columns=["latitude", "longitude", "timePeriod"])
    if df.empty:
        return None

    # 强度：子集序号 = 成员组序号（行序成员优先已由分组保证）
    intensity = {}
    if src_path is not None:
        for s in range(1, nsub + 1):
            try:
                intensity[s - 1] = _subset_intensity(src_path, s)
            except Exception as e:
                print(f"[track] {storm_id}: 子集 {s} 强度提取失败"
                      f"（{type(e).__name__}: {e}），该成员无强度")

    groups, current, last_tau = [], [], None
    for tau, lat, lon in zip(df["timePeriod"], df["latitude"], df["longitude"]):
        if pd.isna(tau) or abs(tau) > 1e15 or not (0 <= tau <= 336):
            continue
        tau_i = int(tau)
        if last_tau is not None and tau_i <= last_tau:
            groups.append(current)
            current = []
        current.append((tau_i, lat, lon))
        last_tau = tau_i
    if current:
        groups.append(current)
    if len(groups) != nsub:
        print(f"[track] {storm_id}: 识别出 {len(groups)} 条成员轨迹"
              f"（消息声明 {nsub} 个子集）")

    members = []
    for i, grp in enumerate(groups):
        inten = intensity.get(i, {})
        pts = tuple(
            spec.TrackPoint(tau=t, lat=float(la), lon=float(lo),
                            wind=inten.get(t, (None, None))[1],
                            pmsl=inten.get(t, (None, None))[0])
            for t, la, lo in grp
            if not (pd.isna(la) or pd.isna(lo)))
        if not pts:
            continue
        member_no = member_ids[i] if i < len(member_ids) else (
            members[-1][0] + 1 if members else 0)
        members.append((member_no, pts))
    if not members:
        return None
    print(f"[track] {storm_id}: {len(members)} 条成员轨迹")
    return spec.StormTracks(storm_id=storm_id, members=tuple(members))
