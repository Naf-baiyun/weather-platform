package com.naf.core.plot;

import java.util.List;
import java.util.Map;

import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonIgnore;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

/**
 * `python plot.py --capabilities` 能力快照的 Java 映射（Jackson 序列化/反序列化）。
 *
 * <p>对应 Python 端 plot.py 的 capabilities() 输出，stdout 中以
 * {@code CAPABILITIES=<json>} 单行压缩 JSON 下发。字段与 Python 端保持
 * snake→camel 一致；Python 端新增字段时反序列化不报错
 * （FAIL_ON_UNKNOWN_PROPERTIES 已关闭），但要用新字段需同步本类。</p>
 *
 * <p>用法：</p>
 * <pre>{@code
 * // 从 plot.py stdout 解析（自动截取 CAPABILITIES= 之后的 JSON）
 * Capabilities caps = Capabilities.fromPlotOutput(stdout);
 *
 * // 或直接解析纯 JSON / 序列化回 JSON
 * Capabilities caps = Capabilities.parse(json);
 * String json = caps.toJson();
 * }</pre>
 *
 * <p>结构预览：</p>
 * <pre>
 * sources[]          机构 + 各自精度 + 各自时效口径（defaultStep/stepInterval/maxStep）
 * areas[]            预设区域
 * products[]         按图类分层：map（产品对象）/ ensemble、point_series（要素 ID 字符串）
 * basemaps / dpi / gifInterval / members / plotTypes / basins   全局参数默认值与范围
 * </pre>
 */
public final class Capabilities {

    /** 共享 mapper：忽略 Python 端新增字段，保证快照向前兼容。 */
    private static final ObjectMapper MAPPER = new ObjectMapper()
            .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false);

    /** stdout 旧格式标记（已废弃，保留兼容：plot.py --capabilities 现输出纯 JSON）。 */
    public static final String LEGACY_MARKER = "CAPABILITIES=";

    private final List<SourceInfo> sources;
    private final List<AreaInfo> areas;
    private final List<ProductLayer> products;
    private final List<String> basemaps;
    private final IntRange dpi;
    private final IntRange gifInterval;
    private final IntRange members;
    private final List<String> plotTypes;
    private final List<String> basins;

    /**
     * 从 plot.py --capabilities 的 stdout 解析。当前输出为纯压缩 JSON，直接解析；
     * 兼容旧格式：若存在 CAPABILITIES= 前缀则自动截取其后内容。
     */
    public static Capabilities fromPlotOutput(String stdout) {
        if (stdout == null || stdout.isBlank()) {
            throw new IllegalArgumentException("plot.py stdout 为空");
        }
        String text = stdout.trim();
        int marker = text.indexOf(LEGACY_MARKER);
        if (marker >= 0) {
            text = text.substring(marker + LEGACY_MARKER.length()).trim();
        }
        int brace = text.indexOf('{');
        if (brace < 0) {
            throw new IllegalArgumentException(
                    "stdout 中未找到 JSON 内容，确认执行的是 plot.py --capabilities");
        }
        return parse(text.substring(brace).trim());
    }

    /** 解析纯 JSON 文本。 */
    public static Capabilities parse(String json) {
        try {
            return MAPPER.readValue(json, Capabilities.class);
        } catch (Exception e) {
            throw new IllegalStateException("capabilities JSON 解析失败：" + e.getMessage(), e);
        }
    }

    /** 序列化回压缩 JSON（与 Python 端输出格式一致）。 */
    public String toJson() {
        return toJson(false);
    }

    /** 序列化 JSON；pretty=true 时带缩进，便于日志排查。 */
    public String toJson(boolean pretty) {
        try {
            return pretty
                    ? MAPPER.writerWithDefaultPrettyPrinter().writeValueAsString(this)
                    : MAPPER.writeValueAsString(this);
        } catch (Exception e) {
            throw new IllegalStateException("capabilities JSON 序列化失败：" + e.getMessage(), e);
        }
    }

    /** 按 type 取图类层（map / ensemble / point_series），没有则返回 null。 */
    public ProductLayer productLayer(String type) {
        return products == null ? null
                : products.stream().filter(l -> l != null && type.equals(l.getType())).findFirst().orElse(null);
    }

    /** 按 id 取机构信息，没有则返回 null。 */
    public SourceInfo source(String id) {
        return sources == null ? null
                : sources.stream().filter(s -> s != null && id.equals(s.getId())).findFirst().orElse(null);
    }

    // ---- Jackson 绑定 ----

    @JsonCreator
    public Capabilities(
            @JsonProperty("sources") List<SourceInfo> sources,
            @JsonProperty("areas") List<AreaInfo> areas,
            @JsonProperty("products") List<ProductLayer> products,
            @JsonProperty("basemaps") List<String> basemaps,
            @JsonProperty("dpi") IntRange dpi,
            @JsonProperty("gifInterval") IntRange gifInterval,
            @JsonProperty("members") IntRange members,
            @JsonProperty("plotTypes") List<String> plotTypes,
            @JsonProperty("basins") List<String> basins) {
        this.sources = sources;
        this.areas = areas;
        this.products = products;
        this.basemaps = basemaps;
        this.dpi = dpi;
        this.gifInterval = gifInterval;
        this.members = members;
        this.plotTypes = plotTypes;
        this.basins = basins;
    }

    public List<SourceInfo> getSources() { return sources; }

    public List<AreaInfo> getAreas() { return areas; }

    public List<ProductLayer> getProducts() { return products; }

    public List<String> getBasemaps() { return basemaps; }

    public IntRange getDpi() { return dpi; }

    public IntRange getGifInterval() { return gifInterval; }

    public IntRange getMembers() { return members; }

    public List<String> getPlotTypes() { return plotTypes; }

    public List<String> getBasins() { return basins; }

    // =====================================================================

    /** 数据源（机构）：分辨率与时效口径都按源下发，不做跨源统一。 */
    public static final class SourceInfo {

        private final String id;
        private final String name;
        private final List<String> resolutions;
        private final Map<String, String> resolutionLabels;
        private final String defaultResolution;
        private final Integer defaultStep;
        private final Integer stepInterval;
        private final Integer maxStep;

        @JsonCreator
        public SourceInfo(
                @JsonProperty("id") String id,
                @JsonProperty("name") String name,
                @JsonProperty("resolutions") List<String> resolutions,
                @JsonProperty("resolutionLabels") Map<String, String> resolutionLabels,
                @JsonProperty("defaultResolution") String defaultResolution,
                @JsonProperty("defaultStep") Integer defaultStep,
                @JsonProperty("stepInterval") Integer stepInterval,
                @JsonProperty("maxStep") Integer maxStep) {
            this.id = id;
            this.name = name;
            this.resolutions = resolutions;
            this.resolutionLabels = resolutionLabels;
            this.defaultResolution = defaultResolution;
            this.defaultStep = defaultStep;
            this.stepInterval = stepInterval;
            this.maxStep = maxStep;
        }

        public String getId() { return id; }

        /** 机构显示名（ECMWF IFS / NCEP GFS）。 */
        public String getName() { return name; }

        /** 支持的分辨率编码，如 ["0p1","0p25"]。 */
        public List<String> getResolutions() { return resolutions; }

        /** 分辨率编码 → 中文标签，如 {"0p1":"0.1°"}。 */
        public Map<String, String> getResolutionLabels() { return resolutionLabels; }

        /** 默认分辨率（EC 为 0p25：0p1 数据量 4 倍、发布晚 2h）。 */
        public String getDefaultResolution() { return defaultResolution; }

        /** 不传 step 时的默认时效（小时）。 */
        public Integer getDefaultStep() { return defaultStep; }

        /** 批量时效的默认步长（小时）。 */
        public Integer getStepInterval() { return stepInterval; }

        /** 官方支持的最长时效（小时）；null = 代码层不设限。 */
        public Integer getMaxStep() { return maxStep; }
    }

    /** 预设预报区域（bbox 四值齐全时覆盖 area）。 */
    public static final class AreaInfo {

        private final String id;
        private final String name;

        @JsonCreator
        public AreaInfo(
                @JsonProperty("id") String id,
                @JsonProperty("name") String name) {
            this.id = id;
            this.name = name;
        }

        public String getId() { return id; }

        public String getName() { return name; }
    }

    /**
     * 出图形态分层：map（数值预报地图图）/ ensemble（单站集合时序图）/
     * point_series（单站确定性时序图）。
     *
     * <p>两类 items 形状不同，由 {@link ProductSource} 内部区分：
     * map 层是产品对象，单站两层是要素 ID 字符串。</p>
     */
    public static final class ProductLayer {

        private final String type;
        private final String label;
        private final String trigger;
        private final String note;
        private final List<ProductSource> sources;

        @JsonCreator
        public ProductLayer(
                @JsonProperty("type") String type,
                @JsonProperty("label") String label,
                @JsonProperty("trigger") String trigger,
                @JsonProperty("note") String note,
                @JsonProperty("sources") List<ProductSource> sources) {
            this.type = type;
            this.label = label;
            this.trigger = trigger;
            this.note = note;
            this.sources = sources;
        }

        /** 图类标识：map / ensemble / point_series。 */
        public String getType() { return type; }

        /** 中文名。 */
        public String getLabel() { return label; }

        /** 触发方式说明（哪些请求参数组合进入本层）。 */
        public String getTrigger() { return trigger; }

        /** 附加说明（单站两层才有），可能为 null。 */
        @JsonInclude(JsonInclude.Include.NON_NULL)
        public String getNote() { return note; }

        public List<ProductSource> getSources() { return sources; }

        /** 按 name 取某机构的 items，没有则返回 null。 */
        public ProductSource source(String name) {
            return sources == null ? null
                    : sources.stream().filter(s -> s != null && name.equals(s.getName()))
                            .findFirst().orElse(null);
        }
    }

    /**
     * 图类层下的按机构分组：{"name":"ecmwf","items":[...]}。
     *
     * <p>items 元素形状由所属图类决定——map 层是 {@link ProductInfo} 对象数组，
     * ensemble / point_series 层是要素 ID 字符串数组；本类按元素形状自动绑定，
     * 用 {@link #getProductItems()} 或 {@link #getElementItems()} 取值。</p>
     */
    public static final class ProductSource {

        private final String name;
        private final List<ProductInfo> productItems;
        private final List<String> elementItems;

        @JsonCreator
        public ProductSource(
                @JsonProperty("name") String name,
                @JsonProperty("items") JsonNode items) {
            this.name = name;
            List<ProductInfo> productItems = null;
            List<String> elementItems = null;
            if (items != null && items.isArray() && items.size() > 0) {
                if (items.get(0).isObject()) {
                    productItems = MAPPER.convertValue(items, new TypeReference<List<ProductInfo>>() { });
                } else {
                    elementItems = MAPPER.convertValue(items, new TypeReference<List<String>>() { });
                }
            }
            this.productItems = productItems;
            this.elementItems = elementItems;
        }

        public String getName() { return name; }

        /** map 层：产品对象清单；其它层为 null。 */
        @JsonIgnore
        public List<ProductInfo> getProductItems() { return productItems; }

        /** ensemble / point_series 层：要素 ID 清单；map 层为 null。 */
        @JsonIgnore
        public List<String> getElementItems() { return elementItems; }

        /** 序列化回 "items" 字段，形状与解析时一致。 */
        @JsonProperty("items")
        public Object getItems() {
            return productItems != null ? productItems : elementItems;
        }
    }

    /** map 层的产品条目（settings.json products 派生）。 */
    @JsonInclude(JsonInclude.Include.NON_NULL)
    public static final class ProductInfo {

        private final String id;
        private final String title;
        private final String family;
        private final Integer minStep;
        private final List<String> layers;
        private final List<String> elements;

        @JsonCreator
        public ProductInfo(
                @JsonProperty("id") String id,
                @JsonProperty("title") String title,
                @JsonProperty("family") String family,
                @JsonProperty("minStep") Integer minStep,
                @JsonProperty("layers") List<String> layers,
                @JsonProperty("elements") List<String> elements) {
            this.id = id;
            this.title = title;
            this.family = family;
            this.minStep = minStep;
            this.layers = layers;
            this.elements = elements;
        }

        /** 产品英文名（请求引用与输出路径的唯一标识）。 */
        public String getId() { return id; }

        /** 产品中文名（仅展示）。 */
        public String getTitle() { return title; }

        /** 色标族（主填色层的 palette），前端色标条据此切换；可能为 null。 */
        public String getFamily() { return family; }

        /** 最早可画时效（小时），请求 step 必须 >= 此值。 */
        public Integer getMinStep() { return minStep; }

        /** 关联图层英文名。 */
        public List<String> getLayers() { return layers; }

        /** 走 elements 通道的产品才有；可能为 null。 */
        public List<String> getElements() { return elements; }
    }

    /** 整型参数的默认值/范围：dpi、gifInterval、members。 */
    @JsonInclude(JsonInclude.Include.NON_NULL)
    public static final class IntRange {

        private final Integer defaultValue;
        private final Integer min;
        private final Integer max;

        @JsonCreator
        public IntRange(
                @JsonProperty("default") Integer defaultValue,
                @JsonProperty("min") Integer min,
                @JsonProperty("max") Integer max) {
            this.defaultValue = defaultValue;
            this.min = min;
            this.max = max;
        }

        @JsonProperty("default")
        public Integer getDefault() { return defaultValue; }

        public Integer getMin() { return min; }

        /** gifInterval 没有上限，此字段可能为 null。 */
        public Integer getMax() { return max; }
    }
}
