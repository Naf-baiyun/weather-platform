# -*- coding: utf-8 -*-
"""GFS 取数：AWS S3 的 .idx + HTTP Range 按变量下载。

GFS 0.25° 每个时效整包约 500 MB，不能整包下载。做法是：
  1. 取同名的 `.idx`（约 40 KB），每行给出一条 GRIB2 消息的起始字节；
  2. 按 FieldSpec.selector = (变量名, 层次, 时效描述) 找到那一条；
  3. 用 `Range: bytes=start-end` 只下载这一条消息（通常 0.3~1 MB）；
  4. 按字段名缓存到 data/gfs/，之后可完全离线复现。
"""
import datetime as dt
import re
import threading
import time
from pathlib import Path

import requests

from core.grib import valid_grib

S3_BASE = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"
MIN_BYTES = 1024
HTTP_TIMEOUT = 40
MAX_ATTEMPTS = 3              # S3 偶发超时/限流；同一时次重试，别跳到旧时次
RETRY_SLEEP = 2
INIT_HOURS = (18, 12, 6, 0)

# .idx 进程内共享缓存：同一 (起报, 时效) 的索引 33 个字段只拉一次，
# 并发预热时省掉 ~98% 的索引请求。idx 是发布后不可变的静态文件，缓存无失效问题。
_IDX_CACHE = {}
_IDX_LOCK = threading.Lock()


def make_client(resol):
    session = requests.Session()
    session.headers.update({"User-Agent": "weather-platform/1.0"})
    return session


def latest_inits():
    """GFS 一天 4 次起报（00/06/12/18 UTC），按新到旧回退。

    只在**当天（UTC 日期）**的起报批次内回退：当天没出就直接失败，
    绝不静默下载跨天旧数据——取历史批次请显式 --init 指定。
    """
    for hour in INIT_HOURS:
        yield dt.datetime.now(dt.timezone.utc).date(), hour


def grib_url(init, step, resol):
    date, hour = init
    stem = (f"gfs.{date:%Y%m%d}/{hour:02d}/atmos/"
            f"gfs.t{hour:02d}z.pgrb2.{resol}.f{step:03d}")
    return f"{S3_BASE}/{stem}"


def cache_path(data_dir, name, init, step, resol, suffix="grib2"):
    """缓存文件位置：{数据源}/{日期}/{时次}z/，与出图目录同构。"""
    date, hour = init
    path = Path(data_dir) / f"{date:%Y%m%d}" / f"{hour:02d}z"
    path.mkdir(parents=True, exist_ok=True)
    return path / f"{name}_{date:%Y%m%d}{hour:02d}_f{step:03d}_{resol}.{suffix}"


def cached_files(data_dir, name, step, resol, suffix="grib2"):
    """按起报时次倒序返回有效缓存（兼容新旧两代目录，见 ECMWF 侧同函数）。

    有效性用 GRIB 魔数判定而非体积：全零场的合法消息只有百来字节。
    """
    pattern = re.compile(
        rf"^{re.escape(name)}_(\d{{8}})(\d{{2}})_f{step:03d}_{re.escape(resol)}\.{re.escape(suffix)}$")
    found = []
    templates = (f"*/*/{name}_*_f{step:03d}_{resol}.{suffix}",      # 新：按日期分层
                 f"{name}_*_f{step:03d}_{resol}.{suffix}")         # 旧：平铺
    seen = set()
    for template in templates:
        for path in Path(data_dir).glob(template):
            if path in seen:
                continue
            seen.add(path)
            match = pattern.match(path.name)
            if match and valid_grib(path):
                date = dt.date(int(match.group(1)[:4]), int(match.group(1)[4:6]),
                               int(match.group(1)[6:]))
                found.append((date, int(match.group(2)), path))
    return sorted(found, reverse=True)


def parse_idx(text):
    """idx 行：序号:起始字节:d=起报:变量:层次:时效描述:（可带额外字段）。"""
    rows = []
    for line in text.splitlines():
        parts = line.split(":")
        if len(parts) >= 6 and parts[1].isdigit():
            rows.append((int(parts[1]), parts[3], parts[4], parts[5]))
    rows.sort(key=lambda row: row[0])
    entries = []
    for i, (start, var, level, fcst) in enumerate(rows):
        entries.append({
            "start": start,
            "end": rows[i + 1][0] if i + 1 < len(rows) else None,
            "var": var, "level": level, "fcst": fcst,
        })
    return entries


def _matches(entry, selector, step):
    """selector 第三项是时效描述的子串，用来区分 APCP 的 6h / 24h 累积。

    f000 是分析场，idx 里的时效描述是 `anl` 而不是 `0 hour fcst`；
    step=0（变温等时段量的基准时效）时两种描述都接受。
    """
    var, level, fcst = selector
    if entry["var"] != var or entry["level"] != level:
        return False
    if step == 0:
        return "anl" in entry["fcst"] or fcst in entry["fcst"]
    return fcst in entry["fcst"]


def _load_idx(session, url):
    """取 (起报, 时效) 的 idx 条目，进程内共享缓存。"""
    with _IDX_LOCK:
        hit = _IDX_CACHE.get(url)
    if hit is not None:
        return hit
    response = session.get(f"{url}.idx", timeout=HTTP_TIMEOUT)
    response.raise_for_status()
    entries = parse_idx(response.text)
    with _IDX_LOCK:
        _IDX_CACHE[url] = entries
    return entries


def _download_grib(session, field, step, resol, init, target):
    url = grib_url(init, step, resol)
    entries = _load_idx(session, url)
    hit = next((e for e in entries
                if _matches(e, field.selector, step)), None)
    if hit is None:
        raise RuntimeError(f"GFS idx 中找不到变量 {field.selector}：{url}.idx")
    end = str(hit["end"] - 1) if hit["end"] else ""
    data = session.get(url, headers={"Range": f"bytes={hit['start']}-{end}"},
                       timeout=HTTP_TIMEOUT)
    data.raise_for_status()
    if not data.content.startswith(b"GRIB"):
        # 体积不作为残片判据：全零/全掩码场（如无冰粒时的 CICEP）经压缩
        # 只有百来字节，是合法消息；残片和错误页一定不是 GRIB 头
        raise RuntimeError(f"GRIB2 片段无效（{len(data.content)} 字节，非 GRIB 头）")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data.content)


def _resolve(session, data_dir, name, step, resol, suffix, downloader,
             refresh, force_init):
    """缓存优先 → 在线按起报时次回退；与 ECMWF 的 force_init 语义保持一致。"""
    today = dt.datetime.now(dt.timezone.utc).date()
    if not refresh:
        for date, hour, path in cached_files(data_dir, name, step, resol, suffix):
            if force_init and (date, hour) != force_init:
                continue
            if session is None or force_init or date >= today:
                print(f"[cache] {path.name}")
                return path, (date, hour)
    if session is None:
        raise RuntimeError(f"离线模式无可用缓存：{name} f{step} {resol}")
    for init in ([force_init] if force_init else latest_inits()):
        date, hour = init
        target = cache_path(data_dir, name, init, step, resol, suffix)
        for attempt in range(1, MAX_ATTEMPTS + 1):
            had_cache = valid_grib(target)
            try:
                downloader(session, init, target)
            except Exception as e:
                if not had_cache:
                    target.unlink(missing_ok=True)
                detail = str(e).strip().replace("\n", " ")[:160]
                # 404 = 该文件官方未发布，确定性失败，重试没有意义
                if attempt < MAX_ATTEMPTS and "404" not in detail:
                    print(f"[retry] {name} 起报 {date} {hour:02d}UTC "
                          f"第 {attempt}/{MAX_ATTEMPTS} 次失败：{type(e).__name__}: {detail}")
                    time.sleep(RETRY_SLEEP)
                    continue
                print(f"[skip] 起报 {date} {hour:02d}UTC 不可用：{type(e).__name__}: {detail}")
                break
            print(f"[ok] 下载 {target.name}（起报 {date} {hour:02d}UTC）")
            return target, init
    raise RuntimeError(f"当天（UTC）起报批次无可用 GFS 数据，且无可用缓存："
                       f"{name} f{step} {resol}（取历史批次请显式 --init 指定）")


def resolve_grib(session, data_dir, field, step, resol, refresh=False, force_init=None):
    """返回 (单变量 GRIB2 缓存路径, 起报时次)。"""
    def download(client, init, target):
        _download_grib(client, field, step, resol, init, target)
    return _resolve(session, data_dir, field.name, step, resol, "grib2",
                    download, refresh, force_init)
