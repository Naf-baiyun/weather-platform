# -*- coding: utf-8 -*-
"""标准地图（合规底图）接入：加载制图方自备的、带审图号的行政边界矢量数据。

本模块**不内置任何国界/省界坐标，也不联网抓取未审核边界**：边界文件必须由
制图方从官方渠道取得后放到 `python/data/standard/`，并在清单里登记审图号。
启用后只画清单里的边界，不再叠加 NaturalEarth 国界/省界和 DataV 市界，
避免「审过的边界 + 未审过的边界」混在一张图上。

清单是 UTF-8 JSON，边界路径相对清单文件所在目录解析：

```json
{
  "approvalNumber": "GS(20xx)xxxx号",
  "source": "自然资源部标准地图服务 / 天地图 1:100万公众版矢量数据",
  "note": "制图方自行填写的数据版本与审核信息",
  "layers": [
    {"path": "china_boundary.geojson", "color": "#333333", "linewidth": 0.8},
    {"path": "china_provinces.shp", "color": "#666666", "linewidth": 0.5}
  ]
}
```
"""
import json
from dataclasses import dataclass
from pathlib import Path

import cartopy.crs as ccrs
from shapely.geometry import shape

MANIFEST_KEYS = frozenset({"approvalNumber", "source", "note", "layers"})
LAYER_KEYS = frozenset({"path", "color", "linewidth", "linestyle", "zorder", "label"})
GEOJSON_SUFFIXES = frozenset({".json", ".geojson"})
SHAPEFILE_SUFFIXES = frozenset({".shp"})


@dataclass(frozen=True)
class BoundaryLayer:
    path: Path
    color: str = "#333333"
    linewidth: float = 0.7
    linestyle: str = "-"
    zorder: float = 6.0
    label: str = ""


@dataclass(frozen=True)
class StandardMap:
    approval_number: str
    source: str
    layers: tuple
    note: str = ""

    @property
    def caption(self):
        return f"审图号：{self.approval_number}　底图：{self.source}"


def _require_text(payload, key, where):
    value = payload.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where} 缺少非空字符串字段 {key}")
    return value.strip()


def _parse_layer(item, base_dir, index):
    where = f"layers[{index}]"
    if not isinstance(item, dict):
        raise ValueError(f"{where} 必须是对象")
    unknown = sorted(set(item) - LAYER_KEYS)
    if unknown:
        raise ValueError(f"{where} 含未知字段 {unknown}，可用：{sorted(LAYER_KEYS)}")
    rel = _require_text(item, "path", where)
    path = (base_dir / rel).resolve()
    if not path.is_file():
        raise ValueError(f"{where} 边界文件不存在：{path}")
    if path.suffix.lower() not in GEOJSON_SUFFIXES | SHAPEFILE_SUFFIXES:
        raise ValueError(f"{where} 只支持 GeoJSON(.json/.geojson) 或 Shapefile(.shp)：{path}")

    linewidth = item.get("linewidth", 0.7)
    zorder = item.get("zorder", 6.0)
    if not isinstance(linewidth, (int, float)) or isinstance(linewidth, bool) or linewidth <= 0:
        raise ValueError(f"{where}.linewidth 必须是正数")
    if not isinstance(zorder, (int, float)) or isinstance(zorder, bool):
        raise ValueError(f"{where}.zorder 必须是数值")
    color = item.get("color", "#333333")
    linestyle = item.get("linestyle", "-")
    label = item.get("label", "")
    if not all(isinstance(v, str) for v in (color, linestyle, label)):
        raise ValueError(f"{where} 的 color / linestyle / label 必须是字符串")
    return BoundaryLayer(path=path, color=color, linewidth=float(linewidth),
                         linestyle=linestyle, zorder=float(zorder), label=label)


def load_standard_map(path):
    """读取并严格校验清单；任何缺失/错误都直接抛错，绝不静默退回未审核底图。"""
    manifest = Path(path).expanduser().resolve()
    if not manifest.is_file():
        raise ValueError(f"标准地图清单不存在：{manifest}")
    try:
        payload = json.loads(manifest.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as e:
        raise ValueError(f"标准地图清单无法解析：{manifest}：{e}") from e
    if not isinstance(payload, dict):
        raise ValueError("标准地图清单必须是 JSON 对象")
    unknown = sorted(set(payload) - MANIFEST_KEYS)
    if unknown:
        raise ValueError(f"标准地图清单含未知字段 {unknown}，可用：{sorted(MANIFEST_KEYS)}")

    layers = payload.get("layers")
    if not isinstance(layers, list) or not layers:
        raise ValueError("标准地图清单的 layers 不能为空，至少登记一个边界图层")
    parsed = tuple(_parse_layer(item, manifest.parent, i)
                   for i, item in enumerate(layers))
    return StandardMap(
        approval_number=_require_text(payload, "approvalNumber", "标准地图清单"),
        source=_require_text(payload, "source", "标准地图清单"),
        note=str(payload.get("note", "")).strip(),
        layers=parsed)


def _geometries(layer):
    """把 GeoJSON / Shapefile 统一读成 shapely 几何列表，坐标系按经纬度处理。"""
    path = layer.path
    if path.suffix.lower() in GEOJSON_SUFFIXES:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        if payload.get("type") != "FeatureCollection" or not payload.get("features"):
            raise ValueError(f"标准地图边界不是非空 FeatureCollection：{path}")
        geometries = [shape(feature["geometry"]) for feature in payload["features"]
                      if feature.get("geometry")]
    else:
        from cartopy.io import shapereader
        geometries = list(shapereader.Reader(str(path)).geometries())
    if not geometries:
        raise ValueError(f"标准地图边界文件没有可用几何：{path}")
    return geometries


def draw(ax, standard_map):
    """按清单绘制全部边界；异常向上抛出，由 render/编排层决定退出码。"""
    total = 0
    for layer in standard_map.layers:
        geometries = _geometries(layer)
        ax.add_geometries(geometries, crs=ccrs.PlateCarree(), facecolor="none",
                          edgecolor=layer.color, linewidth=layer.linewidth,
                          linestyle=layer.linestyle, zorder=layer.zorder)
        total += len(geometries)
        print(f"[map] 标准地图边界 {layer.path.name}：{len(geometries)} 条"
              f"{'（' + layer.label + '）' if layer.label else ''}")
    print(f"[map] 审图号 {standard_map.approval_number}，共 {total} 条边界")
    return total
