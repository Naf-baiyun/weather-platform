# -*- coding: utf-8 -*-
"""一键预热离线回归所需的 GRIB / ATCF 缓存（数据不入库，见 .gitignore）。

    python scripts/fetch_testdata.py
    python scripts/fetch_testdata.py --manifest tests/fixtures/manifest.json --refresh

只下载字段缓存、不出图；遍历当前注册表里的所有非派生字段，因此以后新增要素
会自动被拉取，不需要维护一份容易过期的文件清单。联网一次之后，
`python -m unittest discover -s tests -v` 可完全离线运行。
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import core.bootstrap  # noqa: E402,F401  必须最先：注入 eccodes DLL
from core import areas, paths, spec  # noqa: E402
from sources import registry  # noqa: E402
from plot import parse_init  # noqa: E402

DEFAULT_MANIFEST = ROOT / "tests" / "fixtures" / "manifest.json"
ATCF_MAX_TAU = 240        # ATCF 是整时次一个文件，预热时取全量路径


def warm_source(name, resol, init, step, refresh):
    adapter = registry.load(name)
    client = adapter.make_client(resol)
    data_root = paths.data_dir(name)
    area = areas.AREAS["china"]
    ok, failed = [], []
    for field_name, field in spec.FIELDS.items():
        if field.derive is not None or field.requires:
            continue  # 派生字段不下载 GRIB
        field_step = ATCF_MAX_TAU if field.data_format == "atcf" else step + field.step_delta
        if field_step < 0:
            continue
        try:
            adapter.load_field(field, field_step, resol, data_root, area,
                               client=client, refresh=refresh, force_init=init)
            ok.append(field_name)
        except Exception as e:  # 取数边界：逐个字段隔离，最后汇总
            failed.append(f"{field_name}: {type(e).__name__}: {e}")
            print(f"[error] {name}/{field_name}: {e}", file=sys.stderr)
    size = sum(f.stat().st_size for f in Path(data_root).glob("*") if f.is_file())
    print(f"[{name}] 字段 {len(ok) + len(failed)}，成功 {len(ok)}，失败 {len(failed)}，"
          f"缓存 {size / 1024 / 1024:.1f} MB")
    return failed


def main(argv=None):
    parser = argparse.ArgumentParser(description="预热离线回归数据")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--refresh", action="store_true", help="忽略已有缓存，强制重下")
    args = parser.parse_args(argv)

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8-sig"))
    init = parse_init(manifest["init"])
    step = int(manifest["step"])
    failed = []
    for name, resol in manifest["resol"].items():
        failed.extend(f"{name}/{e}" for e in warm_source(
            name, resol, init, step, args.refresh))
    if failed:
        print(f"[fail] {len(failed)} 个字段拉取失败，详见上方 [error]")
        return 2
    print("[ok] 离线回归数据已就绪，可运行：python -m unittest discover -s tests -v")
    return 0


if __name__ == "__main__":
    sys.exit(main())
