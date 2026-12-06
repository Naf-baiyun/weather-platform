package com.naf.core.enums;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-12-06 下午3:32
 * @Description: python命令枚举
 * @Version: 1.0
 */
public enum PyCommandEnum {


    CAPABILITIES("--capabilities");

    private String name;

    PyCommandEnum(String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
