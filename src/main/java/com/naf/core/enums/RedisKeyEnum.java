package com.naf.core.enums;

//redis key
public enum RedisKeyEnum {

    MODELS("weather::models"),
    AREAS("weather::areas"),
    PRODUCTS("weather::products"),
    BASEMAPS("weather::basemaps"),
    DPI("weather::dpi"),
    GIF_INTERVAL("weather::gifInterval"),
    MEMBERS("weather::members"),
    PLOT_TYPES("weather::plotTypes"),
    BASINS("weather::basins");

    private final String key;

    RedisKeyEnum(String key) {
        this.key = key;
    }


    public String getKey() {
        return key;
    }
}
