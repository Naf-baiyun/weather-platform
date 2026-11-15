# -*- coding: utf-8 -*-
"""ECMWF Open Data 取数层：起报时次回退、HTTP 下载、GRIB 缓存与读取。

只接收 core.spec.FieldSpec，不认识任何具体要素的颜色或画法。
"""
import datetime as dt
import re
from pathlib import Path

from core.grib import crop, pick_var  # noqa: F401  保留 source.* 调用名，实现移至公共层

MIN_GRIB_BYTES = 1024        # 小于该体积的下载结果视为损坏（step=0 的空累积场除外）
MAX_RETRIES = 3
RETRY_AFTER = 5
INIT_DAYS_BACK = 3
INIT_HOURS = (18, 12, 6, 0)


def make_client(resol):
    """默认 maximum_retries=500 / retry_after=120 会在网络差时静默挂死。"""
    from ecmwf.opendata import Client
    return Client(source="ecmwf", resol=resol,
                  maximum_retries=MAX_RETRIES, retry_after=RETRY_AFTER)


def latest_inits(days_back=INIT_DAYS_BACK):
    """IFS oper 一天 4 次起报（00/06/12/18 UTC），按新到旧回退 3 天。"""
    now = dt.datetime.now(dt.timezone.utc)
    for d in range(0, days_back + 1):
        date = (now - dt.timedelta(days=d)).date()
        for hour in INIT_HOURS:
            yield date, hour


def request_of(field, step):
    req = dict(type="fc", levtype=field.levtype, param=field.param, step=step)
    if field.levelist is not None:
        req["levelist"] = field.levelist
    return req


def cached_files(data_dir, prefix, step, resol):
    """按起报时次倒序返回有效缓存（忽略 0 字节等损坏文件）。"""
    pattern = re.compile(
        rf"^{re.escape(prefix)}_(\d{{8}})(\d{{2}})_f{step:03d}_{re.escape(resol)}\.grib$")
    found = []
    for path in Path(data_dir).glob(f"{prefix}_*_f{step:03d}_{resol}.grib"):
        m = pattern.match(path.name)
        if m and path.stat().st_size > MIN_GRIB_BYTES:
            date = dt.date(int(m.group(1)[:4]), int(m.group(1)[4:6]), int(m.group(1)[6:]))
            found.append((date, int(m.group(2)), path))
    return sorted(found, reverse=True)


def grib_path(data_dir, prefix, init, step, resol):
    """缓存文件名的唯一拼装点：日期 + 起报小时 + 时效 + 分辨率。"""
    date, hour = init
    return Path(data_dir) / f"{prefix}_{date:%Y%m%d}{hour:02d}_f{step:03d}_{resol}.grib"


def resolve_data(client, data_dir, field, step, resol,
                 refresh=False, force_init=None):
    """返回 (grib 文件, (起报日期, 起报小时))；缓存优先，否则联网回退。

    `force_init` 有两种来源：叠图时由第一个字段锁定时次，或 Java 用 --init
    指定确定的起报时次。显式指定时次后，该时次的缓存不再受「只要当日」限制，
    否则回补历史时次会反复重下同一份数据。
    """
    prefix = field.prefix
    today = dt.datetime.now(dt.timezone.utc).date()
    if not refresh:
        for date, hour, path in cached_files(data_dir, prefix, step, resol):
            if force_init and (date, hour) != force_init:
                continue
            if client is None or force_init or date >= today:
                print(f"[cache] {path.name}")
                return path, (date, hour)

    if client is None:  # --offline
        raise RuntimeError(f"离线模式无可用缓存：{prefix} f{step} {resol}，请去掉 --offline 拉数")

    inits = [force_init] if force_init else latest_inits()
    for init in inits:
        date, hour = init
        target = grib_path(data_dir, prefix, init, step, resol)
        req = dict(request_of(field, step), date=date.isoformat(), time=f"{hour:02d}")
        had_cache = target.exists() and target.stat().st_size > MIN_GRIB_BYTES
        try:
            client.retrieve(req, target)
        except Exception as e:
            # 下载失败只清理本次留下的残片，绝不删掉本来就有效的历史缓存
            if not had_cache:
                target.unlink(missing_ok=True)
            # 打印异常正文：参数不存在 / levelist 不支持时能一眼看出来，不会静默回退 3 天
            detail = str(e).strip().replace("\n", " ")[:160]
            print(f"[skip] 起报 {date} {hour:02d}UTC 不可用：{type(e).__name__}: {detail}")
            continue
        if target.stat().st_size < MIN_GRIB_BYTES:
            target.unlink(missing_ok=True)
            print(f"[skip] 起报 {date} {hour:02d}UTC 下载为空，已丢弃")
            continue
        print(f"[ok] 下载 {target.name}（起报 {date} {hour:02d}UTC）")
        return target, init
    raise RuntimeError(f"近 {INIT_DAYS_BACK} 天无可用 ECMWF 开放数据，且无可用缓存："
                       f"{prefix} f{step} {resol}")
