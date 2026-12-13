package com.naf.core.dto;

import java.util.List;

import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * map 层的产品条目（settings.json products 派生）。
 */
@JsonInclude(JsonInclude.Include.NON_NULL)
public final class ProductInfo {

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

    @Override
    public String toString() {
        return "ProductInfo{id='" + id + "', title='" + title + "', family='" + family
                + "', minStep=" + minStep + ", layers=" + layers + ", elements=" + elements + "}";
    }
}
