package com.naf.enums;

/**
 * 预警类型枚举类
 */
public enum WarningTypeEnum {
    RAIN_STORM("暴雨"),
    TYPHOON("台风"),
    THUNDER("雷电"),
    HIGH_TEMP("高温"),
    COLD("寒冷"),
    FOG("大雾"),
    HAZE("灰霾"),
    ICE("道路结冰"),
    GEOLOGICAL_DISASTER("地质灾害");

    private final String chineseName;

    WarningTypeEnum(String chineseName) {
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
     * @param chinese 中文名称（如 "暴雨"）
     * @return 匹配的枚举值，若未找到则返回 null
     */
    public static WarningTypeEnum fromChinese(String chinese) {
        if (chinese == null) {
            return null;
        }
        for (WarningTypeEnum type : values()) {
            if (type.chineseName.equals(chinese)) {
                return type;
            }
        }
        return null;
    }
}
