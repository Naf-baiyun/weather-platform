package com.naf.bean.warning;

import com.naf.enums.WarningLevelEnum;
import com.naf.enums.WarningTypeEnum;

/**
 * 天气预警接口，后续bean都实现这个接口
 */
public interface WeatherWarning {

    //获取预警图
    String getWarningRegionPic();

    //预警发布日期
    String getPublishDate();

    //影响区域
    String getAlarmArea();

    //预警类型
    WarningTypeEnum getWarningType();

    //预警级别
    WarningLevelEnum getWarningLevel();

    //预警描述信息
    String getWarningDesc();
    }
