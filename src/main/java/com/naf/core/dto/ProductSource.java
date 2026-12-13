package com.naf.core.dto;

import java.util.List;

import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonIgnore;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

/**
 * 图类层下的按机构分组：{"name":"ecmwf","items":[...]}。
 *
 * <p>items 元素形状由所属图类决定——map 层是 {@link ProductInfo} 对象数组，
 * ensemble / point_series 层是要素 ID 字符串数组；本类按元素形状自动绑定，
 * 用 {@link #getProductItems()} 或 {@link #getElementItems()} 取值。</p>
 */
public final class ProductSource {

    /** 共享 mapper：忽略 Python 端新增字段，保证快照向前兼容。 */
    private static final ObjectMapper MAPPER = new ObjectMapper()
            .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false);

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

    @Override
    public String toString() {
        return "ProductSource{name='" + name + "', items="
                + (productItems != null ? productItems : elementItems) + "}";
    }
}
