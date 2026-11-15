package com.naf.plot;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 绘图请求参数（方法传参 DTO）。
 *
 * <p>字段与 python/plot.py 的 REQUEST_FIELDS 白名单一一对应，camelCase 由
 * Python 端自动转 snake_case。序列化时只输出非空字段，null 一律不下发，
 * 交给 Python 端使用默认值。</p>
 *
 * <p>用法（链式 setter）：</p>
 * <pre>{@code
 * Map<String, Object> result = plotService.plot(new PlotRequest()
 *         .source("ecmwf")
 *         .elements(List.of("t2m"))
 *         .init("2026111400")
 *         .stepStart(0).stepEnd(72).stepInterval(3)   // 时效区间
 *         .area("guangdong")
 *         .gif(true).gifInterval(500));
 * }</pre>
 */
public class PlotRequest {

    private String source;            // ecmwf / gfs，默认 ecmwf
    private List<String> elements;    // 要素 ID 列表，与 product/layers 互斥
    private String product;           // 单个产品名
    private String layers;            // 自由叠图图层名，逗号分隔
    private List<Integer> steps;      // 多时效批量（显式列表），与 step/stepRange 互斥
    private Integer stepStart;        // 时效区间 start（与 stepEnd 搭配）
    private Integer stepEnd;          // 时效区间 end
    private Integer stepInterval;     // 时效区间步长，默认 3
    private String init;              // 起报时次 YYYYMMDDHH，不传自动选最新
    private String area;              // china / south / guangdong
    private Double lonMin;            // 自定义 bbox，四值齐全才生效，覆盖 area
    private Double latMin;
    private Double lonMax;
    private Double latMax;
    private String resol;             // ecmwf: 0p1/0p25，gfs: 0p25
    private String basemap;           // 10m / 50m / 110m
    private Integer dpi;              // 50~600
    private Boolean provinces;        // 是否叠省界
    private Boolean cities;           // 是否叠市级边界
    private String title;             // 自定义标题
    private Boolean offline;          // true=只用本地缓存
    private Boolean refresh;          // 强制重新拉数
    private Double figWidth;          // 画布宽（英寸）
    private Double figHeight;         // 画布高（英寸）
    private Double mapAspect;         // 地图宽高比
    private Boolean equalAspect;      // 严格等比例
    private String standardMap;       // 标准地图清单路径（相对 python/ 目录）
    private Boolean strictBasemap;    // 底图失败即报错
    private Boolean gif;              // 多时效拼 GIF 动画
    private Integer gifInterval;      // GIF 每帧毫秒，默认 600

    public PlotRequest source(String v) { this.source = v; return this; }

    public PlotRequest elements(List<String> v) { this.elements = v; return this; }

    public PlotRequest product(String v) { this.product = v; return this; }

    public PlotRequest layers(String v) { this.layers = v; return this; }

    public PlotRequest steps(List<Integer> v) { this.steps = v; return this; }

    public PlotRequest step(int v) { this.steps = List.of(v); return this; }

    public PlotRequest stepStart(Integer v) { this.stepStart = v; return this; }

    public PlotRequest stepEnd(Integer v) { this.stepEnd = v; return this; }

    public PlotRequest stepInterval(Integer v) { this.stepInterval = v; return this; }

    public PlotRequest init(String v) { this.init = v; return this; }

    public PlotRequest area(String v) { this.area = v; return this; }

    public PlotRequest bbox(double lonMin, double latMin, double lonMax, double latMax) {
        this.lonMin = lonMin;
        this.latMin = latMin;
        this.lonMax = lonMax;
        this.latMax = latMax;
        return this;
    }

    public PlotRequest resol(String v) { this.resol = v; return this; }

    public PlotRequest basemap(String v) { this.basemap = v; return this; }

    public PlotRequest dpi(Integer v) { this.dpi = v; return this; }

    public PlotRequest provinces(Boolean v) { this.provinces = v; return this; }

    public PlotRequest cities(Boolean v) { this.cities = v; return this; }

    public PlotRequest title(String v) { this.title = v; return this; }

    public PlotRequest offline(Boolean v) { this.offline = v; return this; }

    public PlotRequest refresh(Boolean v) { this.refresh = v; return this; }

    public PlotRequest figWidth(Double v) { this.figWidth = v; return this; }

    public PlotRequest figHeight(Double v) { this.figHeight = v; return this; }

    public PlotRequest mapAspect(Double v) { this.mapAspect = v; return this; }

    public PlotRequest equalAspect(Boolean v) { this.equalAspect = v; return this; }

    public PlotRequest standardMap(String v) { this.standardMap = v; return this; }

    public PlotRequest strictBasemap(Boolean v) { this.strictBasemap = v; return this; }

    public PlotRequest gif(Boolean v) { this.gif = v; return this; }

    public PlotRequest gifInterval(Integer v) { this.gifInterval = v; return this; }

    /**
     * 转成 Python 端 `--request` 接受的 Map：只保留非空字段。
     * steps 与 stepRange 互斥、bbox 四值齐全才输出——规则由 Python 端统一校验，
     * 这里只做结构组装，拼错参数会在 Python 端得到明确报错。
     */
    public Map<String, Object> toMap() {
        Map<String, Object> map = new LinkedHashMap<>();
        putIfNotNull(map, "source", source);
        putIfNotNull(map, "elements", elements);
        putIfNotNull(map, "product", product);
        putIfNotNull(map, "layers", layers);
        putIfNotNull(map, "steps", steps);
        if (stepStart != null && stepEnd != null) {
            Map<String, Object> range = new LinkedHashMap<>();
            range.put("start", stepStart);
            range.put("end", stepEnd);
            range.put("interval", stepInterval != null ? stepInterval : 3);
            map.put("step_range", range);
        }
        putIfNotNull(map, "init", init);
        putIfNotNull(map, "area", area);
        if (lonMin != null && latMin != null && lonMax != null && latMax != null) {
            map.put("bbox", List.of(lonMin, latMin, lonMax, latMax));
        }
        putIfNotNull(map, "resol", resol);
        putIfNotNull(map, "basemap", basemap);
        putIfNotNull(map, "dpi", dpi);
        putIfNotNull(map, "provinces", provinces);
        putIfNotNull(map, "cities", cities);
        putIfNotNull(map, "title", title);
        putIfNotNull(map, "offline", offline);
        putIfNotNull(map, "refresh", refresh);
        putIfNotNull(map, "fig_width", figWidth);
        putIfNotNull(map, "fig_height", figHeight);
        putIfNotNull(map, "map_aspect", mapAspect);
        putIfNotNull(map, "equal_aspect", equalAspect);
        putIfNotNull(map, "standard_map", standardMap);
        putIfNotNull(map, "strict_basemap", strictBasemap);
        putIfNotNull(map, "gif", gif);
        putIfNotNull(map, "gif_interval", gifInterval);
        return map;
    }

    private static void putIfNotNull(Map<String, Object> map, String key, Object value) {
        if (value != null) {
            map.put(key, value);
        }
    }
}
