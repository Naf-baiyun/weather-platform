# -*- coding: utf-8 -*-
"""数据预热：把指定起报时次 / 多个时效的字段 GRIB 全部下载进缓存，不出图。

之后业务出图全部命中缓存，秒级返回。EC / GFS 都支持：
    python scripts/fetch_data.py --source ecmwf --step-range 0 168 3
    python scripts/fetch_data.py --source gfs --step-range 0 168 3
    python scripts/fetch_data.py --source ecmwf --products t2m,wind10 --step-range 0 72 3
    python scripts/fetch_data.py --source ecmwf --elements t2m,msl --steps 0,6,12

stdout 最后一行 FETCH_RESULT=<json>，Java 可解析预热结果。
"""
import argparse
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.bootstrap  # noqa: F401  统一 UTF-8 输出

from core import paths, spec
from core import areas
from plot import expand_steps, parse_init, resolve_layers
from sources import registry

# 覆盖全球的裁剪范围：缓存按整文件落盘，裁剪只作用于返回的 DataArray，
# 预热用全球范围即可与出图时的区域无关
GLOBAL_AREA = {"lon": (0.0, 360.0), "lat": (-90.0, 90.0)}


def _layers_for_products(names):
    """批量产品的图层并集（去重保序）。"""
    unknown = [n for n in names if n not in spec.PRODUCTS]
    if unknown:
        raise ValueError(f"未知产品 {unknown}，可用：{sorted(spec.PRODUCTS)}")
    merged, seen = [], set()
    for name in names:
        for layer_name in spec.PRODUCTS[name].layers:
            if layer_name not in seen:
                seen.add(layer_name)
                merged.append(layer_name)
    return [spec.LAYERS[n] for n in merged]


def collect_fields(args):
    """确定要预热的图层并收集字段（派生字段不入下载列表，依赖字段会展开）。"""
    if getattr(args, "ens", False):
        # 集合场 + 确定性对比线（oper t2m/tp）：run_ensemble 两个线都要，
        # 漏预热的话出图时要串行补下 oper 字段。t2m/tp 是普通 grib 字段，
        # 会走下面的 sfc bundle 合并路径，每个时效一次请求
        return [spec.FIELDS[n] for n in ("ens_t2m", "ens_tp", "t2m", "tp")]
    if args.elements or args.layers:
        ns = SimpleNamespace(elements=args.elements, layers=args.layers,
                             product=None)
        layers, _, _ = resolve_layers(ns)
    else:
        names = sorted(spec.PRODUCTS) if args.all_products \
            else [n.strip() for n in args.products.split(",") if n.strip()]
        if not names:
            raise ValueError("products 为空；--all-products 或 --products 二选一")
        layers = _layers_for_products(names)
    field_names = spec.fields_for_layers(layers)
    return [spec.FIELDS[n] for n in field_names if spec.FIELDS[n].derive is None]


def main(argv=None):
    parser = argparse.ArgumentParser(description="EC/GFS 数据预热（只下载缓存，不出图）")
    parser.add_argument("--source", choices=registry.SOURCE_NAMES,
                        default=registry.DEFAULT_SOURCE, help="数据源")
    parser.add_argument("--products", help="按产品预热，逗号分隔（默认全部产品）")
    parser.add_argument("--all-products", action="store_true", help="全部产品")
    parser.add_argument("--elements", help="按要素 ID 预热，逗号分隔（与 products 互斥）")
    parser.add_argument("--layers", help="按图层名预热，逗号分隔（与 elements 互斥）")
    parser.add_argument("--ens", action="store_true",
                        help="预热 enfo 集合场（ens_t2m/ens_tp），与 products/elements/layers 互斥")
    parser.add_argument("--step", type=int, default=None, help="单时效（小时）")
    parser.add_argument("--steps", help="多时效列表，如 0,6,12,24")
    parser.add_argument("--step-range", nargs=3, type=int,
                        metavar=("START", "END", "INTERVAL"),
                        help="时效区间，如 --step-range 0 168 3")
    parser.add_argument("--init", help="起报时次 YYYYMMDDHH；逗号分隔可一次拉多个批次"
                                     "（如 2026112300,2026112312），不传自动选最新可用")
    parser.add_argument("--resol", default=None, help="分辨率，留空用该源默认")
    parser.add_argument("--mirror", choices=("azure", "aws", "ecmwf"), default="azure",
                        help="EC 镜像（GFS 忽略）：azure=微软云官方复制源，实测国内最快最稳")
    parser.add_argument("--workers", type=int, default=12,
                        help="并发下载线程数（1~16，默认 12）")
    parser.add_argument("--refresh", action="store_true", help="忽略缓存强制重新下载")
    args = parser.parse_args(argv)

    if args.products and (args.all_products or args.elements or args.layers):
        parser.error("--products 与 --all-products / --elements / --layers 互斥")
    if args.all_products and (args.elements or args.layers):
        parser.error("--all-products 与 --elements / --layers 互斥")
    if args.ens and (args.products or args.all_products or args.elements or args.layers):
        parser.error("--ens 与 --products / --all-products / --elements / --layers 互斥")
    if args.ens and args.source != "ecmwf":
        parser.error("--ens 仅支持 ecmwf（enfo 集合流）")
    if not any([args.step, args.steps, args.step_range]):
        parser.error("需要指定时效：--step / --steps / --step-range 三选一")
    if args.refresh:
        print("[warn] --refresh 会忽略缓存整批重新下载，全量预热不建议使用")

    adapter = registry.load(args.source)
    resol = args.resol or adapter.default_resol
    if resol not in adapter.resols:
        raise ValueError(f"{args.source} 不支持 resol={resol!r}，可用：{list(adapter.resols)}")

    step_range = ({"start": args.step_range[0], "end": args.step_range[1],
                   "interval": args.step_range[2]}
                  if args.step_range else None)
    steps = expand_steps(args.step, args.steps, step_range)
    # --init 支持逗号分隔多批次：逐批下载，某批官方未发布按失败计数不中断
    inits = [parse_init(part) for part in args.init.split(",")] \
        if args.init else [None]
    data_root = paths.data_dir(args.source)
    fields = collect_fields(args)
    mirror = args.mirror
    workers = max(1, min(args.workers, 16))
    mirror_note = f"，EC 镜像 {mirror}" if args.source == "ecmwf" else ""
    print(f"==> 数据源 {adapter.display_name}，分辨率 {adapter.resol_label(resol)}，"
          f"{len(steps)} 个时效（{steps[0]}~{steps[-1]}h），{len(fields)} 个下载字段，"
          f"{len(inits)} 个起报批次，并发 {workers} 线程{mirror_note}")

    # 并发下载：每个工作线程持有独立 client（requests.Session / ecmwf-opendata
    # Client 都不宜多线程共享同一实例），thread-local 惰性创建
    _tls = threading.local()

    def thread_client():
        c = getattr(_tls, "client", None)
        if c is None:
            c = _tls.client = adapter.make_client(resol, mirror)
        return c

    ok, failed, skipped, errors = 0, 0, 0, []
    count_lock = threading.Lock()
    locked_inits = []
    started = time.monotonic()
    prefetch_fn = getattr(adapter, "prefetch", None)

    for batch_no, init in enumerate(inits, start=1):
        # 1) 锁定起报时次：显式指定直接用；未指定时串行探测（并发下"首字段
        #    锁定"无法成立，先用一个轻量字段试水）
        locked_init = init
        if locked_init is None:
            probe_client = adapter.make_client(resol, mirror)
            probe_done = False
            for step in steps:
                for field in fields:
                    if step + field.step_delta < 0 or field.data_format == "bufr":
                        continue
                    try:
                        _, got = adapter.load_field(
                            field, step + field.step_delta, resol, data_root,
                            GLOBAL_AREA, client=probe_client,
                            refresh=args.refresh, force_init=None)
                        locked_init = got
                        print(f"==> 批次 {batch_no} 起报时次锁定 "
                              f"{got[0]:%Y-%m-%d} {got[1]:02d}UTC")
                        probe_done = True
                        break
                    except Exception as e:
                        print(f"[probe] {field.name} f{step:03d} 不可用：{e}")
                if probe_done:
                    break
            if not probe_done:
                raise RuntimeError("近 3 天无可用数据，无法锁定起报时次")

        # 2) 组装任务：支持 prefetch 的源（EC）按"时效 × 层型"合并成 bundle，
        #    请求量除以字段数；不支持的源（GFS）逐字段并发
        bundle_jobs = []      # (step, 该步的全部非派生 grib 字段)
        field_jobs = []       # (field, field_step) 逐字段回退 / GFS 主路径
        prefetchable = [f for f in fields if f.data_format == "grib"]
        bufr_fields = [f for f in fields if f.data_format == "bufr"]
        for step in steps:
            step_fields = [f for f in prefetchable if step + f.step_delta >= 0]
            if not step_fields:
                continue
            if prefetch_fn:
                bundle_jobs.append((step, step_fields))
            else:
                field_jobs.extend((f, step + f.step_delta) for f in step_fields)
        for f in bufr_fields:      # BUFR 轨迹整时次一个文件，每批只拉一次
            field_jobs.append((f, steps[0] + f.step_delta))
        ens_fields = [f for f in fields if f.data_format == "grib_ens"]
        for step in steps:         # 集合场逐时效单独缓存（enfo/ef 每时效一个文件）
            field_jobs.extend((f, step + f.step_delta) for f in ens_fields)

        # 3a) EC bundle 预取（并发跨时效）
        if bundle_jobs and prefetch_fn:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = {
                    pool.submit(prefetch_fn, sf, step, resol, data_root,
                                thread_client(), args.refresh, locked_init):
                    (step, sf)
                    for step, sf in bundle_jobs
                }
                for fut in as_completed(futures):
                    step, sf = futures[fut]
                    try:
                        covered, failed_levtypes = fut.result()
                        with count_lock:
                            ok += len(covered)
                        # 失败层型的字段回退逐字段
                        for f in sf:
                            if f.levtype in failed_levtypes:
                                field_jobs.append((f, step + f.step_delta))
                    except Exception as e:
                        # bundle 整体失败：该步全部字段回退逐字段
                        for f in sf:
                            field_jobs.append((f, step + f.step_delta))
                        print(f"[warn] bundle f{step:03d} 失败，回退逐字段："
                              f"{type(e).__name__}: {e}")

        # 3b) 逐字段并发下载（GFS 主路径 / EC 回退路径 / BUFR）
        def _field_job(field, field_step):
            c = thread_client()
            adapter.load_field(field, field_step, resol, data_root, GLOBAL_AREA,
                               client=c, refresh=args.refresh,
                               force_init=locked_init)

        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {
                pool.submit(_field_job, f, fs): (f, fs)
                for f, fs in field_jobs
            }
            for fut in as_completed(futures):
                field, field_step = futures[fut]
                label = f"{field.name} f{field_step:03d}"
                try:
                    fut.result()
                    with count_lock:
                        ok += 1
                    print(f"[fetch] {label} ok")
                except Exception as e:
                    if "404" in str(e):
                        # 该时效整文件未发布，属预期跳过
                        with count_lock:
                            skipped += 1
                        print(f"[skip] {label} 官方未发布（404）")
                    else:
                        with count_lock:
                            failed += 1
                            errors.append({"field": field.name, "step": field_step,
                                           "error": f"{type(e).__name__}: {e}"})
                        print(f"[warn] {label} 失败：{type(e).__name__}: {e}")

        if locked_init is not None:
            locked_inits.append(locked_init)

    elapsed = time.monotonic() - started
    init_tags = [f"{d:%Y%m%d}{h:02d}" for d, h in locked_inits]
    result = {
        "mode": "fetch", "source": args.source,
        "sourceLabel": adapter.display_name,
        "resol": resol, "mirror": mirror, "workers": workers,
        "init": init_tags[0] if len(init_tags) == 1 else (init_tags or None),
        "steps": steps, "fields": sorted({f.name for f in fields}),
        "downloaded": ok, "failed": failed, "skippedUnpublished": skipped,
        "errors": errors,
        "elapsedSeconds": round(elapsed, 1),
    }
    print("FETCH_RESULT=" + json.dumps(result, ensure_ascii=False))
    return 2 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"[error] {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(2)
