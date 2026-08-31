package com.naf.bean.warning;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import lombok.Data;

import java.util.List;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-08-02 下午3:04
 * @Description: 深圳天气非官方api响应根结构
 * @Version: 1.0
 */
@Data
@JsonIgnoreProperties(ignoreUnknown = true) // 忽略 JSON 中 Java 类没有的字段
public class SzmbWeatherWarningResponse {
    /** 深圳市各区预警列表（含已解除和生效中的预警） */
    private List<SzmbWeatherWarning> subAlarm;

    /** 深汕特别合作区预警列表 */
    private List<SzmbWeatherWarning> sshzqAlarm;

    /** 香港预警列表（通常为空） */
    private List<SzmbWeatherWarning> xgAlarm;

    /** 深圳全市最新预警文字摘要 */
    private String alarmInfo;

    /** 深汕合作区最新预警文字摘要 */
    private String alarmSSInfo;

    /** 最新一条预警的记录 ID（字符串类型） */
    private String recID;

    /** 深圳最新预警的发布时间，格式 yyyy-MM-dd HH:mm:ss */
    private String alarmDate;

    /** 深汕合作区最新预警的发布时间，格式 yyyy-MM-dd HH:mm:ss */
    private String alarmSSDate;

    /** 预警信号数字编码汇总（字符串，如 "616"） */
    private String ingnalNum;
}
