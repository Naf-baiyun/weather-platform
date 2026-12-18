package com.naf.core.dto;

import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.JsonNode;

/**
 * 图类层下的按机构分组：{"name":"ecmwf","items":[...]}。
 *
 * <p>items 保留 Python 下发的原始 JSON：map 层是 {@link ProductInfo} 对象数组，
 * ensemble / point_series 层是要素 ID 字符串数组。本层不做类型转换，
 * 避免在 DTO 内部再持有独立的 ObjectMapper。</p>
 */
public final class ProductSource {

    private final String name;
    private final JsonNode items;

    @JsonCreator
    public ProductSource(
            @JsonProperty("name") String name,
            @JsonProperty("items") JsonNode items) {
        this.name = name;
        this.items = items;
    }

    public String getName() { return name; }

    @JsonProperty("items")
    public JsonNode getItems() { return items; }

    @Override
    public String toString() {
        return "ProductSource{name='" + name + "', items=" + items + "}";
    }
}
