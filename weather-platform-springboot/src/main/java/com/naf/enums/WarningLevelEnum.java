package com.naf.enums;

public enum WarningLevelEnum {

    BLUE("蓝色"),
    YELLOW("黄色"),
    ORANGE("橙色"),
    RED("红色");

    private final String chineseName;

    WarningLevelEnum(String chineseName) {
        this.chineseName = chineseName;
    }

    /**
     * 获取中文名称
     */
    public String getChineseName() {
        return chineseName;
    }

    /**
     * 根据中文名称匹配枚举值
     * @param chinese 中文名称（如 "橙色"）
     * @return 匹配的枚举值，若未找到则返回 null
     */
    public static WarningLevelEnum fromChinese(String chinese) {
        if (chinese == null) {
            return null;
        }
        for (WarningLevelEnum level : values()) {
            if (level.chineseName.equals(chinese)) {
                return level;
            }
        }
        return null;
    }

}
