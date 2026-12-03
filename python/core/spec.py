# -*- coding: utf-8 -*-
"""公共数据结构与注册表。

渲染引擎只认 LayerSpec，不认任何具体气象要素；字段目录、样式目录、产品配方
分别由数据源包注册进来，新增要素不需要改公共引擎。
"""
import hashlib
from dataclasses import dataclass, fields, replace
from typing import Any, Callable, Optional

import numpy as np
from matplotlib.colors import is_color_like

from core import settings


@dataclass(frozen=True)
class FieldSpec:
    """一个字段的取数方式与单位换算。

    普通字段按 param/levtype 下载 GRIB；派生字段（requires + derive）不下载，
    由编排层在依赖字段就绪后现场计算，用于开放数据里不直接提供的要素。
    """
    name: str
    prefix: str = ""                 # 缓存文件名前缀（派生字段留空）
    param: str = ""                  # ecmwf-opendata 请求参数（派生字段留空）
    levtype: str = ""                # sfc / pl（派生字段留空）
    levelist: Optional[int] = None
    grib_names: tuple = ()           # cfgrib 打开后的变量名候选
    to_display: Optional[Callable] = None   # DataArray -> DataArray（K→°C 等）
    units: str = ""
    label: str = ""
    requires: tuple = ()             # 派生字段依赖的字段名（先于自身加载）
    derive: Optional[Callable] = None    # {字段名: DataArray} -> DataArray
    step_delta: int = 0              # 相对 --step 的时效偏移（变温等时段量用）
    selector: tuple = ()             # 数据源私有选择键；GFS 用 (GRIB2 变量名, 层次, 时效描述)
    data_format: str = "grib"        # grib / atcf / bufr；由各源的 adapter 决定取数链，编排层不判断


@dataclass(frozen=True)
class LayerSpec:
    """一个图层怎么画：颜色、色阶、线型、层级全在这里，业务分支为零。"""
    name: str
    field: Optional[str] = None      # 单字段图层；多字段图层（风羽 u/v）用 fields
    kind: str = "contourf"           # contourf / contour / barbs / quiver / extrema / values / tc_track
    levels: Optional[np.ndarray] = None
    cmap: Any = None                 # 字符串或 matplotlib Colormap 对象
    norm: Any = None                 # 可选：Normalize / BoundaryNorm，按数值精确映射颜色
    palette: str = ""                # 调色板家族名（填色层配色编辑用；空=不可按家族换色）
    colors: Any = None               # 单色字符串，或与 levels 等长的颜色序列（分段等值线）
    extend: str = "both"
    alpha: float = 1.0
    linewidths: Any = 0.8           # 数值，或与 levels 等长的线宽序列
    linestyle: str = "-"
    zorder: int = 1
    clabel: bool = False
    clabel_fmt: str = "%.0f"
    fontsize: float = 7.0
    smooth: int = 0                  # 等值线平滑窗口（奇数，0/1 不平滑）
    colorbar: bool = False           # 一张图只允许一个主色标
    colorbar_label: str = ""
    colorbar_ticks: Any = None       # 可选：自定义色标刻度数组
    colorbar_ticklabels: Any = None  # 可选：与 colorbar_ticks 等长的文字标签（分类色标用）
    colorbar_groups: tuple = ()      # 可选：色标分组名，((起, 止, 名称), ...)，横向标在色标上方
    cat_levels: int = 0              # 分类填色专用：>0 时按 (类-1)*cat_levels+档位 解码分场平滑
    fields: tuple = ()               # 多字段图层（如风场 u/v）优先于 field
    label: str = ""
    # 风羽/风矢箭头（kind="barbs" / "quiver"）专用，共用 stride 与抽稀密度
    stride: int = 0                  # 抽稀步长，0=自动
    barb_density: int = 45           # 自动抽稀时每个方向的目标个数（0.25° 约 1200 个矢量）
    barb_length: float = 4.0
    barb_increments: Optional[dict] = None   # m/s 量级；None 用 matplotlib 默认（节）
    # 风矢箭头（kind="quiver"）专用
    quiver_scale: Optional[float] = None     # None=matplotlib 自适应；数值越小箭头越长
    quiver_width: float = 0.0035             # 箭杆宽度（英寸）
    quiver_unit: bool = False                # 方向模式：矢量归一化，箭头等长只表方向
    # 网格数值标注（kind="values"）专用：填色面上按格点逐行铺数值（TT 格点图画法）
    value_stride: int = 0            # 抽稀步长，0=自动（每轴约 40 个数值）；文字颜色复用 colors
    value_fmt: str = "%.0f"          # 数值格式（printf 风格，同 clabel_fmt）
    # 极值标注（kind="extrema"）专用：阈值内局部极值打 H/L，符号在上数值在下
    extrema_radius: int = 8                  # 邻域半径（格点），判定局部中心的窗口
    extrema_min: float = 998.0               # 极小值阈值：低于此值才标 L
    extrema_max: float = 1020.0              # 极大值阈值：高于此值才标 H
    extrema_min_sep: int = 20                # 同类中心最小间隔（格点），避免密密麻麻
    extrema_fontsize: float = 9.0
    extrema_high_color: str = "#c0392b"      # H 中心颜色，可由外部配置覆盖
    extrema_low_color: str = "#2166ac"       # L 中心颜色，可由外部配置覆盖


@dataclass(frozen=True)
class ProductSpec:
    """产品 = 有序图层名列表，单要素产品就是只有一个图层的配方。

    elements 记录 settings.json 里的原始要素清单（layers 显式清单型为空），
    仅供 --describe 回显，渲染只认 layers。
    """
    name: str
    title: str
    layers: tuple
    elements: tuple = ()


@dataclass(frozen=True)
class TrackPoint:
    """台风轨迹单点：时效（小时）+ 位置 + 可选强度。"""
    tau: int
    lat: float
    lon: float
    wind: Optional[float] = None    # m/s
    pmsl: Optional[float] = None    # hPa


@dataclass(frozen=True)
class StormTracks:
    """一个风暴的轨迹集合：members 每项 = (成员号, 轨迹点序列)。

    确定性轨迹成员号固定 0；集合轨迹成员号来自 ensembleMemberNumber。
    """
    storm_id: str
    members: tuple = ()             # tuple[(int, tuple[TrackPoint, ...]), ...]

    def mean_track(self):
        """按 tau 对齐求集合平均轨迹；成员数 <= 1 时返回 None。"""
        if len(self.members) < 2:
            return None
        by_tau = {}
        for _, points in self.members:
            for p in points:
                by_tau.setdefault(p.tau, []).append(p)
        out = []
        for tau in sorted(by_tau):
            pts = by_tau[tau]
            winds = [p.wind for p in pts if p.wind is not None]
            pmsls = [p.pmsl for p in pts if p.pmsl is not None]
            out.append(TrackPoint(
                tau=tau,
                lat=sum(p.lat for p in pts) / len(pts),
                lon=sum(p.lon for p in pts) / len(pts),
                wind=sum(winds) / len(winds) if winds else None,
                pmsl=sum(pmsls) / len(pmsls) if pmsls else None))
        return tuple(out)

    def extent(self, pad=4.0):
        """轨迹点包围盒（外扩 pad 度），返回 (lon0, lat0, lon1, lat1)。"""
        pts = [p for _, ps in self.members for p in ps]
        lons = [p.lon for p in pts]
        lats = [p.lat for p in pts]
        return (min(lons) - pad, min(lats) - pad,
                max(lons) + pad, max(lats) + pad)


@dataclass(frozen=True)
class TrackCollection:
    """一次取数返回的全部风暴轨迹；status 见 plot.py 的 TC 状态契约。"""
    stream: str = ""                # oper / enfo
    status: str = "ok"              # ok / no_active_tc
    storms: tuple = ()              # tuple[StormTracks, ...]


# 三个字典对象始终保持不变，切换数据源时只换内容，模块内外引用全部有效。
# 每家的注册表单独存一份快照：--describe 可逐源列举，出图时只激活一家（禁止跨源叠图）。
FIELDS = {}
LAYERS = {}
PRODUCTS = {}
_SNAPSHOTS = {}
_ACTIVE_SOURCE = None


def activate(name):
    """激活某个数据源的注册表；首次激活时导入该源包（导入即注册）。

    不能用 `clear_registry() + import_module()` 反复加载：Python 会缓存已导入的
    模块，第二次不会再执行注册语句，结果是空表。这里改成保存/恢复快照。
    产品定义来自 settings.json 的 products 段（唯一来源），在源包导入完成后注册，
    快照里自然包含 JSON 产品。
    """
    global _ACTIVE_SOURCE
    if _ACTIVE_SOURCE == name:
        return
    if _ACTIVE_SOURCE is not None:
        _SNAPSHOTS[_ACTIVE_SOURCE] = (dict(FIELDS), dict(LAYERS), dict(PRODUCTS))
    _ACTIVE_SOURCE = name
    FIELDS.clear()
    LAYERS.clear()
    PRODUCTS.clear()
    if name in _SNAPSHOTS:
        fields, layers, products = _SNAPSHOTS[name]
        FIELDS.update(fields)
        LAYERS.update(layers)
        PRODUCTS.update(products)
    else:
        from importlib import import_module
        import_module(f"sources.{name}")
        register_settings_products(name)
        _SNAPSHOTS[name] = (dict(FIELDS), dict(LAYERS), dict(PRODUCTS))


def active_source():
    return _ACTIVE_SOURCE


def _register(mapping, key, value, kind):
    """重名直接报错：两家数据源的 t2m / tp 同名，静默覆盖会串数据。"""
    if key in mapping:
        raise ValueError(
            f"{kind} 重复注册 {key!r}；同一数据源内不允许重名，"
            f"跨数据源请用 spec.activate() 切换注册表")
    mapping[key] = value
    return value


def register_field(item):
    return _register(FIELDS, item.name, item, "字段")


def register_layer(item):
    return _register(LAYERS, item.name, item, "图层")


def register_product(item):
    return _register(PRODUCTS, item.name, item, "产品")


_NON_CONFIG_FIELDS = frozenset({
    "name", "field", "fields", "kind",              # 图层身份 / 取数结构
    "quiver_unit",                                  # 渲染方式（科学口径，不开放覆盖）
    "levels", "colorbar_ticks", "colorbar_ticklabels",  # 刻度：业务阈值留在代码里
    "palette",                                      # 调色板家族名：代码登记，不开放覆盖
})

# 填色层 cmap 重建器：{图层名: builder(layer, colors) -> Colormap}。
# 由各源的 styles 模块在注册图层时调用 register_cmap_rebuilder 登记——builder
# 捕获锚点值/档位与溢出色，apply_style 只负责换颜色、绝不改 levels/norm。
# 未登记的填色层（matplotlib 内置色名，如 YlGnBu）不支持自定义配色。
_CMAP_REBUILDERS = {}


def register_cmap_rebuilder(layer_name, builder):
    """登记填色层配色重建器；builder(layer, colors) 返回新 Colormap。"""
    _CMAP_REBUILDERS[layer_name] = builder


def cmap_rebuilder(layer_name):
    return _CMAP_REBUILDERS.get(layer_name)


def apply_style(layer, product=None):
    """按 settings.json 全局/产品级 + 请求覆盖生成新 LayerSpec；不改注册表里的原对象。

    只允许改颜色等非刻度样式字段；刻度（levels / colorbar_ticks）、图层身份、
    取数结构不开放覆盖，避免改到业务口径或偷换字段。
    填色层的 colors 数组经重建器转成 Colormap（颜色数必须与锚点数一致）；
    等值线/风羽等图层直接替换 colors。
    """
    overrides = settings.style_overrides(layer.name, active_source(), product)
    if not overrides:
        return layer
    allowed = {f.name for f in fields(LayerSpec)} - _NON_CONFIG_FIELDS
    unknown = set(overrides) - allowed
    if unknown:
        raise ValueError(
            f"图层 {layer.name} 的样式覆盖字段非法：{sorted(unknown)}；"
            f"可用：{sorted(allowed)}")
    for key, value in overrides.items():
        if key != "colors" and not key.endswith("_color"):
            continue
        values = value if isinstance(value, (list, tuple)) else (value,)
        if not all(isinstance(v, str) and is_color_like(v) for v in values):
            raise ValueError(f"图层 {layer.name} 的 {key} 不是合法颜色：{value!r}")
    colors = overrides.get("colors")
    if isinstance(colors, (list, tuple)) and layer.kind in FILL_KINDS:
        builder = cmap_rebuilder(layer.name)
        if builder is None:
            raise ValueError(
                f"图层 {layer.name} 不支持自定义配色（内置色名色阶，无锚点数组）")
        cmap = builder(layer, colors)
        overrides = {k: v for k, v in overrides.items() if k != "colors"}
        overrides["cmap"] = cmap
    return replace(layer, **overrides)


def register_settings_products(source):
    """把 settings.json 的 products.<source> 注册进 PRODUCTS；activate() 导入源包后调用。

    layers 型（显式图层清单）先注册；elements 型（要素组合，可引用产品/图层/字段）
    按不动点解析——每轮至少注册一个、引用全部可解析为止，引用悬空（如指向已删除
    的产品）直接报错。styles 里的图层名必须属于该产品配方。
    """
    explicit, combined = [], []
    for name, cfg in settings.products(source).items():
        title = cfg["title"]
        layers, elements = cfg.get("layers"), cfg.get("elements")
        styles_cfg = cfg.get("styles") or {}
        if layers:
            explicit.append((name, title, layers, styles_cfg))
        else:
            combined.append((name, title, elements, styles_cfg))
    for name, title, layer_names, styles_cfg in explicit:
        unknown = [n for n in layer_names if n not in LAYERS]
        if unknown:
            raise ValueError(f"产品 {source}.{name} 引用了不存在的图层 {unknown}；"
                             f"用 --describe 查看全部图层")
        validate_stack([LAYERS[n] for n in layer_names])
        _register_checked_styles(source, name, styles_cfg, layer_names)
        register_product(ProductSpec(name=name, title=title, layers=tuple(layer_names)))

    pending = list(combined)
    while pending:
        progressed, deferred = False, []
        for name, title, elements, styles_cfg in pending:
            items = [str(n).strip() for n in elements]
            catalog = element_catalog()
            unknown = [n for n in items if n not in catalog]
            if unknown:
                deferred.append((name, title, elements, styles_cfg, unknown))
                continue
            layers, _, _ = resolve_elements(items)
            layer_names = tuple(layer.name for layer in layers)
            _register_checked_styles(source, name, styles_cfg, layer_names)
            register_product(ProductSpec(name=name, title=title,
                                         layers=layer_names, elements=tuple(items)))
            progressed = True
        if not progressed:
            detail = "; ".join(f"{n} 缺少要素 {u}" for n, _, _, _, u in deferred)
            raise ValueError(
                f"settings.products.{source} 存在无法解析的要素引用"
                f"（检查是否引用了已删除的产品/图层）：{detail}")
        pending = [(n, t, e, s) for n, t, e, s, _ in deferred]


def _register_checked_styles(source, name, styles_cfg, layer_names):
    """产品级 styles 的图层名必须属于该产品配方，防止手滑写错图层名后静默失效。"""
    bad = set(styles_cfg) - set(layer_names)
    if bad:
        raise ValueError(f"产品 {source}.{name} 的 styles 引用了配方外的图层 {sorted(bad)}")


def layer_fields(layer):
    """一个图层依赖的字段名（有序）：多字段图层用 fields，否则用 field。

    渲染层和编排层共用这个函数，避免两处对「哪些字段要取数」理解不一致。
    """
    names = tuple(layer.fields) if layer.fields else ((layer.field,) if layer.field else ())
    if not names or any(not name for name in names):
        raise ValueError(f"图层 {layer.name} 未指定有效字段（field 或 fields）")
    return names


def fields_for_layers(layer_specs):
    """收集图层所需字段，去重、保持顺序，并先展开派生字段的依赖。

    返回顺序即编排层的加载顺序，保证 derive 执行时依赖字段已在 data 里。
    """
    names, visiting = [], set()

    def add(name):
        if name in visiting:
            raise ValueError(f"字段依赖存在循环：{name}")
        field = FIELDS.get(name)
        if field is not None:
            visiting.add(name)
            for dependency in field.requires:
                add(dependency)
            visiting.discard(name)
        if name not in names:
            names.append(name)

    for layer in layer_specs:
        for name in layer_fields(layer):
            add(name)
    return names


# ---------------------------------------------------------------- 要素（Java 端传入的对外标识）
def required_step(layers):
    """一组图层所需的最小时效（所有字段的最大回取量）。

    --describe 的 minStep、取数前校验、批量出图的 skip 判定都走这里，
    保证三处不会各自写一遍 `max(-step_delta)` 而逐渐漂移。
    """
    deltas = [-FIELDS[f].step_delta for f in fields_for_layers(layers) if f in FIELDS]
    return max(deltas + [0])


def _min_step(layer_names):
    return required_step([LAYERS[n] for n in layer_names])


def single_colorbar(layers):
    """只保留第一个 colorbar 图层；不改原 LayerSpec，返回修正后的新列表。"""
    fixed, seen_bar = [], False
    for layer in layers:
        if layer.colorbar:
            if seen_bar:
                layer = replace(layer, colorbar=False)
            else:
                seen_bar = True
        fixed.append(layer)
    return fixed


def _default_layer_for_field(name):
    """字段名兜底成一个默认图层：优先带色标的填色层，其次任意单字段图层。"""
    candidates = [layer for layer in LAYERS.values() if layer_fields(layer) == (name,)]
    filled = [layer for layer in candidates if layer.kind == "contourf"]
    for layer in filled:
        if layer.colorbar:
            return layer
    return (filled or candidates or [None])[0]


def _catalog_entry(kind, title, layer_names):
    layers = [LAYERS[n] for n in layer_names]
    return {
        "kind": kind,
        "title": title,
        "layers": list(layer_names),
        "fields": list(fields_for_layers(layers)),
        "minStep": _min_step(layer_names),
    }


def element_catalog():
    """对 Java 暴露的要素表：产品名 > 图层名 > 字段名，新增注册项自动进表。

    Java 端不必硬编码白名单，启动时拉 --describe 即可拿到全部可用要素。
    """
    catalog = {}
    for name, product in PRODUCTS.items():
        catalog[name] = _catalog_entry("product", product.title, list(product.layers))
    for name, layer in LAYERS.items():
        if name not in catalog:
            catalog[name] = _catalog_entry("layer", layer.label or name, [name])
    for name, field in FIELDS.items():
        if name in catalog:
            continue
        default = _default_layer_for_field(name)
        if default is not None:
            catalog[name] = _catalog_entry("field", field.label or name, [default.name])
    return catalog


FILL_KINDS = ("contourf",)


def validate_stack(layers):
    """叠图硬约束：一张图只允许一个主填色层。

    两个 contourf 会互相覆盖，且只能显示一个色标，属于误导性出图；
    等值线 / 风羽 / 风矢可以任意叠加，由 zorder 决定前后层次。
    自由组合、产品配方、Java 的 elements 数组都走这里统一裁决，
    不让各要素样式脚本自己决定「谁盖谁」。
    """
    fills = [layer.name for layer in layers if layer.kind in FILL_KINDS]
    if len(fills) > 1:
        raise ValueError(
            f"一张图只能有一个填色要素（收到 {fills}）；"
            f"请保留一个填色层，其余改用等值线 / 风羽 / 网格数值图层")
    return layers


def resolve_elements(elements):
    """把 1~N 个要素 ID 展开成可叠加的图层列表。

    返回 (layers, 中文标题, 文件名用的组合 ID)。多个要素按传入顺序叠加，
    同名图层自动去重；一张图只允许一个主填色层（由 validate_stack 裁决）。
    """
    if isinstance(elements, str):
        items = [n.strip() for n in elements.split(",") if n.strip()]
    else:
        items = [str(n).strip() for n in elements if str(n).strip()]
    if not items:
        raise ValueError("elements 不能为空，至少传一个要素")
    catalog = element_catalog()
    unknown = [n for n in items if n not in catalog]
    if unknown:
        raise ValueError(f"未知要素 {unknown}；用 --describe 查看全部 {len(catalog)} 个可用要素")

    layers, seen, titles = [], set(), []
    for name in items:
        entry = catalog[name]
        titles.append(entry["title"])
        for layer_name in entry["layers"]:
            if layer_name not in seen:
                seen.add(layer_name)
                layers.append(LAYERS[layer_name])

    validate_stack(layers)
    fixed = single_colorbar(layers)

    ident = "-".join(items)
    if len(ident) > 60:
        ident = ident[:48] + "-" + hashlib.md5(ident.encode("utf-8")).hexdigest()[:8]
    return fixed, " + ".join(titles), ident
