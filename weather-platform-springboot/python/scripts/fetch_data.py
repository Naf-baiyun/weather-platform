# -*- coding: utf-8 -*-
"""数据预热：把指定起报时次 / 多个时效的字段 GRIB 全部下载进缓存，不出图。

之后业务出图全部命中缓存，秒级返回。EC / GFS 都支持：
    python scripts/fetch_data.py --source ecmwf --step-range 0 168 3
    python scripts/fetch_data.py --source gfs --step-range 0 168 3
    python scripts/fetch_data.py --source ecmwf --products t2m,ht --step-range 0 72 3
    python scripts/fetch_data.py --source ecmwf --elements t2m,msl --steps 0,6,12

stdout 最后一行 FETCH_RESULT=<json>，Java 可解析预热结果。
"""
import argparse
import json
import sys
import time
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
    parser.add_argument("--step", type=int, default=None, help="单时效（小时）")
    parser.add_argument("--steps", help="多时效列表，如 0,6,12,24")
    parser.add_argument("--step-range", nargs=3, type=int,
                        metavar=("START", "END", "INTERVAL"),
                        help="时效区间，如 --step-range 0 168 3")
    parser.add_argument("--init", help="起报时次 YYYYMMDDHH；不传自动选最新可用")
    parser.add_argument("--resol", default=None, help="分辨率，留空用该源默认")
    parser.add_argument("--refresh", action="store_true", help="忽略缓存强制重新下载")
    args = parser.parse_args(argv)

    if args.products and (args.all_products or args.elements or args.layers):
        parser.error("--products 与 --all-products / --elements / --layers 互斥")
    if args.all_products and (args.elements or args.layers):
        parser.error("--all-products 与 --elements / --layers 互斥")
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
    init = parse_init(args.init)
    data_root = paths.data_dir(args.source)
    fields = collect_fields(args)
    print(f"==> 数据源 {adapter.display_name}，分辨率 {adapter.resol_label(resol)}，"
          f"{len(steps)} 个时效（{steps[0]}~{steps[-1]}h），{len(fields)} 个下载字段")

    client = adapter.make_client(resol)
    ok, failed, errors = 0, 0, []
    locked_init = init
    started = time.monotonic()
    for step in steps:
        for field in fields:
            field_step = step + field.step_delta
            if field_step < 0:
                continue       # 时段诊断量的基准时效为负：该时效本来就没有这个字段
            label = f"{field.name} f{field_step:03d}"
            try:
                _, this_init = adapter.load_field(
                    field, field_step, resol, data_root, GLOBAL_AREA,
                    client=client, refresh=args.refresh, force_init=locked_init)
                if locked_init is None:
                    locked_init = this_init     # 锁定首个字段发现的最新可用时次
                    print(f"==> 起报时次锁定 {this_init[0]:%Y-%m-%d} {this_init[1]:02d}UTC")
                ok += 1
                print(f"[fetch] {label} ok")
            except Exception as e:
                failed += 1
                errors.append({"field": field.name, "step": field_step,
                               "error": f"{type(e).__name__}: {e}"})
                print(f"[warn] {label} 失败：{type(e).__name__}: {e}")

    elapsed = time.monotonic() - started
    init_tag = (f"{locked_init[0]:%Y%m%d}{locked_init[1]:02d}"
                if locked_init else None)
    result = {
        "mode": "fetch", "source": args.source,
        "sourceLabel": adapter.display_name,
        "resol": resol, "init": init_tag,
        "steps": steps, "fields": sorted({f.name for f in fields}),
        "downloaded": ok, "failed": failed, "errors": errors,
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
