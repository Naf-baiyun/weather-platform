package com.naf.core.dto;

import java.util.List;

import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * 出图形态分层：map（数值预报地图图）/ ensemble（单站集合时序图）/
 * point_series（单站确定性时序图）。
 *
 * <p>两类 items 形状不同，{@link ProductSource} 保留原始 JSON：
 * map 层是产品对象，单站两层是要素 ID 字符串。</p>
 */
public final class ProductLayer {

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

    @Override
    public String toString() {
        return "ProductLayer{type='" + type + "', label='" + label + "', trigger='" + trigger
                + "', note='" + note + "', sources=" + sources + "}";
    }
}
