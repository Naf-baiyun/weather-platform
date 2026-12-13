package com.naf.core.dto;

import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * 预设预报区域（bbox 四值齐全时覆盖 area）。
 *
 * <p>对应 capabilities JSON 中 {@code areas[]} 数组的元素。</p>
 */
public final class AreaInfo {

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

    @Override
    public String toString() {
        return "AreaInfo{id='" + id + "', name='" + name + "'}";
    }
}
