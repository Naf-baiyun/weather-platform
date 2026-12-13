package com.naf.core.enums;

//redis key
public enum RedisKeyEnum {

    MODELS("weather::models");

    private final String key;

    RedisKeyEnum(String key) {
        this.key = key;
    }


    public String getKey() {
        return key;
    }
}
