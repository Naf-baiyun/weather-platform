package com.naf.bean.warning;

import com.fasterxml.jackson.annotation.JsonProperty;
import com.naf.enums.WarningLevelEnum;
import com.naf.enums.WarningTypeEnum;
import lombok.Data;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-08-02 下午2:23
 * @Description: 深圳天气非官方Api预警接口
 * @Version: 1.0
 */
@Data
public class SzmbWeatherWarning implements WeatherWarning{

    /** 预警配图（大图）的相对路径，如 "202608/83505.png" */
    private String pic;

    /** 预警配图（缩略图）的相对路径，如 "202608/83505_ss.png"（部分元素可能缺失） */
    private String picS;

    /** 预警信号数字编码（内部标识），如 64=暴雨橙色，4=地质灾害黄色 */
    private int ingnalnum;

    /** 预警发布时间，格式 yyyy-MM-dd HH:mm:ss */
    private String date;

    /** 预警记录唯一ID */
    private long recID;

    /** 影响区域，多个区域用顿号分隔，如 "大鹏新区、大鹏湾、大亚湾" */
    private String alarmArea;

    /** 预警类型：暴雨、台风、雷电、高温、寒冷、大雾、灰霾、道路结冰、地质灾害等 */
    private String alarmType;

    /** 预警等级颜色：蓝、黄、橙、红 */
    private String alarmColor;

    /** 预警图标名称（拼音），如 "baoyuchengse"、"dizhizaihaihuangse" */
    private String icon;

    /** 预警全文内容，包含发布单位、时间、区域、防御指引等 */
    private String str;

    /** 是否为深汕特别合作区预警（subAlarm 中可能出现，缺失时为 null） */
    @JsonProperty("isShenShan")
    private Boolean shenShan;

    /** 是否为深圳市预警（subAlarm 中可能出现，缺失时为 null） */
    @JsonProperty("isShenZhen")
    private Boolean shenZhen;

    /** 是否与台风相关：0=否，1=是 */
    private int ifTyphoon;

    /** 展示排序序号，数字越小越靠前 */
    private int order;


    @Override
    public String getWarningRegionPic() {
        return pic;
    }

    @Override
    public String getPublishDate() {
        return date;
    }

    @Override
    public WarningTypeEnum getWarningType() {
        return WarningTypeEnum.fromChinese(alarmType);
    }

    @Override
    public WarningLevelEnum getWarningLevel() {
        return WarningLevelEnum.fromChinese(alarmColor);
    }

    @Override
    public String getWarningDesc() {
        return str;
    }
}
