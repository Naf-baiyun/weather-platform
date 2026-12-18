# -*- coding: utf-8 -*-
"""一次性迁移：config/settings.json → runtime.json + color.json + product.json。

用法：
    python scripts/migrate_settings.py

规则：
- runtime.json：runtime + areas（原样，转严格 JSON）
- color.json：{version:1, palettes:{name:[颜色...]}}（只放填色色板）
- product.json：{version:1, <源>:[{name,title,layers|elements,styles,...}]}
  * 产品级 styles = 原产品自带 styles（当前为空） + 该产品 layers 中引用到的全局线色
    这样迁移前后每一张图的线色逐像素一致；未被引用的全局线色不再落盘，走代码默认。
  * 产品行为字段 showValues / values / basin 在此留空（默认代码值），
    后续由前端设置页按产品写入。
- 原 settings.json / settings.yaml 重命名为 .legacy 备份，不删除。
"""
import json
from pathlib import Path

import json5

CONFIG = Path(__file__).resolve().parents[1] / "config"


def dump(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    print(f"写出 {path.name}: {path.stat().st_size} bytes")


def main():
    src = CONFIG / "settings.json"
    payload = json5.loads(src.read_text(encoding="utf-8-sig"))

    runtime = {"runtime": payload.get("runtime") or {},
               "areas": payload.get("areas") or {}}
    dump(CONFIG / "runtime.json", runtime)

    palettes = {name: list(cfg["colors"])
                for name, cfg in (payload.get("styles", {}).get("palettes") or {}).items()
                if not name.startswith("_") and isinstance(cfg, dict)
                and isinstance(cfg.get("colors"), list)}
    dump(CONFIG / "color.json", {"version": 1, "palettes": palettes})

    global_layers = payload.get("styles", {}).get("layers") or {}
    products = {}
    for source, items in (payload.get("products") or {}).items():
        if source.startswith("_"):
            continue
        out_items = []
        for item in items:
            entry = {k: item[k] for k in ("name", "title", "layers", "elements")
                     if k in item}
            layers = item.get("layers") or []
            styles = {k: dict(v) for k, v in (item.get("styles") or {}).items()}
            for layer_name in layers:
                if layer_name in global_layers and layer_name not in styles:
                    styles[layer_name] = dict(global_layers[layer_name])
            if styles:
                entry["styles"] = styles
            out_items.append(entry)
        products[source] = out_items
    dump(CONFIG / "product.json", {"version": 1, **products})

    for legacy in (CONFIG / "settings.json", CONFIG / "settings.yaml"):
        if legacy.exists():
            target = legacy.with_suffix(legacy.suffix + ".legacy")
            if not target.exists():
                legacy.rename(target)
                print(f"备份 {legacy.name} → {target.name}")


if __name__ == "__main__":
    main()
