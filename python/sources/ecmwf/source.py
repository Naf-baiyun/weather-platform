# -*- coding: utf-8 -*-
"""ECMWF Open Data 取数层：起报时次回退、HTTP 下载、GRIB 缓存与读取。

只接收 core.spec.FieldSpec，不认识任何具体要素的颜色或画法。
"""
import datetime as dt
import re
from pathlib import Path

from core.grib import crop, valid_grib, pick_var  # noqa: F401  保留 source.* 调用名，实现移至公共层

MAX_RETRIES = 3
RETRY_AFTER = 5
INIT_HOURS = (18, 12, 6, 0)


def make_client(resol, mirror="azure"):
    """按镜像构造客户端；默认 azure（官方复制源，实测国内线路最快最稳）。

    主站直连当前网络环境 TLS 握手被 reset（10054），azure/aws 是 ECMWF 官方
    公布的完整复制源，数据与主站字节级一致。默认 maximum_retries=500 /
    retry_after=120 会在网络差时静默挂死，必须显式收紧。
    """
    from ecmwf.opendata import Client
    return Client(source=mirror, resol=resol,
                  maximum_retries=MAX_RETRIES, retry_after=RETRY_AFTER)


def latest_inits():
    """IFS oper 一天 4 次起报（00/06/12/18 UTC），按新到旧回退。

    只在**当天（UTC 日期）**的起报批次内回退：当天没出就直接失败，
    绝不静默下载跨天旧数据——取历史批次请显式 --init 指定。
    """
    for hour in INIT_HOURS:
        yield dt.datetime.now(dt.timezone.utc).date(), hour


def request_of(field, step, number=None):
    req = dict(type="fc", levtype=field.levtype, param=field.param, step=step)
    if field.data_format == "grib_ens":
        # 集合字段：selector 前两项 = (stream, type)，官方 index 里集合成员
        # 是 type=pf / number=1..50，客户端会映射到文件名里的 -ef
        req["stream"], req["type"] = field.selector[:2]
        if number:
            # members<50 时只取前 N 个成员；不传 = 全部 50 个扰动成员
            req["number"] = number
    if field.levelist is not None:
        req["levelist"] = field.levelist
    return req


def cached_files(data_dir, prefix, step, resol):
    """按起报时次倒序返回有效缓存（GRIB 魔数判定残片，体积不作依据）。

    同时兼容两代目录：新的 `{日期}/{时次}z/` 分层结构与旧版平铺目录，
    旧缓存命中则继续用，不会因为目录升级而重复下载。
    """
    pattern = re.compile(
        rf"^{re.escape(prefix)}_(\d{{8}})(\d{{2}})_f{step:03d}_{re.escape(resol)}\.grib$")
    found = []
    templates = (f"*/*/{prefix}_*_f{step:03d}_{resol}.grib",      # 新：按日期分层
                 f"{prefix}_*_f{step:03d}_{resol}.grib")          # 旧：平铺
    seen = set()
    for template in templates:
        for path in Path(data_dir).glob(template):
            if path in seen:
                continue
            seen.add(path)
            m = pattern.match(path.name)
            if m and valid_grib(path):
                date = dt.date(int(m.group(1)[:4]), int(m.group(1)[4:6]), int(m.group(1)[6:]))
                found.append((date, int(m.group(2)), path))
    return sorted(found, reverse=True)


def grib_path(data_dir, prefix, init, step, resol):
    """缓存文件位置：{数据源}/{日期}/{时次}z/（只算路径，落盘前才建目录）。"""
    date, hour = init
    return (Path(data_dir) / f"{date:%Y%m%d}" / f"{hour:02d}z"
            / f"{prefix}_{date:%Y%m%d}{hour:02d}_f{step:03d}_{resol}.grib")


def resolve_data(client, data_dir, field, step, resol,
                 refresh=False, force_init=None, number=None):
    """返回 (grib 文件, (起报日期, 起报小时))；缓存优先，否则联网回退。

    `force_init` 有两种来源：叠图时由第一个字段锁定时次，或 Java 用 --init
    指定确定的起报时次。显式指定时次后，该时次的缓存不再受「只要当日」限制，
    否则回补历史时次会反复重下同一份数据。
    `number` 仅集合字段生效：members<50 时按官方 number 关键字只下载前 N 个
    成员（HTTP 按段取）；缓存文件是全成员的，命中时不影响。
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
        req = dict(request_of(field, step, number),
                   date=date.isoformat(), time=f"{hour:02d}")
        had_cache = valid_grib(target)
        try:
            # 目录在确认要下载时才建：时效 404 / 批次未发布的空跑不留空目录
            target.parent.mkdir(parents=True, exist_ok=True)
            client.retrieve(req, target)
        except Exception as e:
            # 下载失败只清理本次留下的残片，绝不删掉本来就有效的历史缓存
            if not had_cache:
                target.unlink(missing_ok=True)
            # 打印异常正文：参数不存在 / levelist 不支持时能一眼看出来，不会静默回退 3 天
            detail = str(e).strip().replace("\n", " ")[:160]
            print(f"[skip] 起报 {date} {hour:02d}UTC 不可用：{type(e).__name__}: {detail}")
            continue
        if not valid_grib(target):
            target.unlink(missing_ok=True)
            print(f"[skip] 起报 {date} {hour:02d}UTC 下载为空，已丢弃")
            continue
        print(f"[ok] 下载 {target.name}（起报 {date} {hour:02d}UTC）")
        return target, init
    raise RuntimeError(f"当天（UTC）起报批次无可用 ECMWF 数据，且无可用缓存："
                       f"{prefix} f{step} {resol}（取历史批次请显式 --init 指定）")


# ---------------------------------------------------------------- 按时效合并 bundle（预热提速专用）
def bundle_path(data_dir, levtype, init, step, resol):
    """bundle 缓存位置：{数据源}/{日期}/{时次}z/bundle_{levtype}_…（只算路径，落盘前才建目录）。"""
    date, hour = init
    return (Path(data_dir) / f"{date:%Y%m%d}" / f"{hour:02d}z"
            / f"bundle_{levtype}_{date:%Y%m%d}{hour:02d}_f{step:03d}_{resol}.grib")


def find_bundle(data_dir, levtype, step, resol, force_init=None):
    """倒序查找 bundle 缓存；bundle 无旧代平铺文件，只查分层目录。"""
    prefix = f"bundle_{levtype}"
    pattern = re.compile(
        rf"^{re.escape(prefix)}_(\d{{8}})(\d{{2}})_f{step:03d}_{re.escape(resol)}\.grib$")
    found = []
    for path in Path(data_dir).glob(f"*/*/{prefix}_*_f{step:03d}_{resol}.grib"):
        m = pattern.match(path.name)
        if m and valid_grib(path):
            date = dt.date(int(m.group(1)[:4]), int(m.group(1)[4:6]), int(m.group(1)[6:]))
            found.append((date, int(m.group(2)), path))
    found.sort(reverse=True)
    today = dt.datetime.now(dt.timezone.utc).date()
    for date, hour, path in found:
        if force_init and (date, hour) != force_init:
            continue
        if force_init or date >= today:
            return path, (date, hour)
    return None, None


def resolve_bundle(client, data_dir, levtype, params, levelists, step, resol,
                   refresh=False, force_init=None):
    """按时效合并下载：一次请求取该步同层型的全部参数（多 param MARS 请求）。

    返回 (bundle 文件, init)。失败抛异常，由调用方决定是否回退逐字段下载。
    """
    if not refresh:
        path, init = find_bundle(data_dir, levtype, step, resol, force_init)
        if path is not None:
            print(f"[cache] {path.name}")
            return path, init
    if client is None:
        raise RuntimeError(f"离线模式无可用缓存：bundle_{levtype} f{step} {resol}")
    inits = [force_init] if force_init else latest_inits()
    last_error = None
    for init in inits:
        date, hour = init
        target = bundle_path(data_dir, levtype, init, step, resol)
        req = dict(type="fc", levtype=levtype,
                   param="/".join(params), step=step)
        if levtype == "pl" and levelists:
            req["levelist"] = "/".join(str(l) for l in levelists)
        had_cache = valid_grib(target)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            client.retrieve(req, target)
        except Exception as e:
            if not had_cache:
                target.unlink(missing_ok=True)
            detail = str(e).strip().replace("\n", " ")[:160]
            last_error = e
            print(f"[skip] bundle {levtype} f{step}（{date} {hour:02d}UTC）：{detail}")
            continue
        if not valid_grib(target):
            target.unlink(missing_ok=True)
            print(f"[skip] bundle {levtype} f{step} 下载为空，已丢弃")
            last_error = RuntimeError("bundle 下载为空")
            continue
        print(f"[ok] 下载 {target.name}（{len(params)} 参数合并）")
        return target, init
    raise last_error or RuntimeError(f"bundle {levtype} f{step} {resol} 下载失败")
