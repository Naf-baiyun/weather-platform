package com.naf.core.dto;

import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * 整型参数的默认值/范围：dpi、gifInterval、members。
 */
@JsonInclude(JsonInclude.Include.NON_NULL)
public final class IntRange {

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

    @Override
    public String toString() {
        return "IntRange{default=" + defaultValue + ", min=" + min + ", max=" + max + "}";
    }
}
