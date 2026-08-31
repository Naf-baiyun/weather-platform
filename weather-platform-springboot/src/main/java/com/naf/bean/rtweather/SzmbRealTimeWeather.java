package com.naf.bean.rtweather;

import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.Data;
import lombok.Getter;
import lombok.Setter;

import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-08-08 下午3:24
 * @Description: 深圳天气实况非官方实体
 * @Version: 1.0
 */
@Data
public class SzmbRealTimeWeather implements RealTimeWeather{
    // 观测时间，格式 "yyyy-MM-dd HH:mm"
    @JsonProperty("date")
    private String date;

    // 本站气压 (hPa)
    @JsonProperty("p")
    private double pressure;

    // 当前气温 (°C)
    @JsonProperty("t")
    private double temperature;

    // 当日最高气温 (°C)
    @JsonProperty("maxt")
    private double maxTemperature;

    // 当日最低气温 (°C)
    @JsonProperty("mint")
    private double minTemperature;

    // 相对湿度 (%)
    @JsonProperty("u")
    private int humidity;

    // 能见度 (km)
    @JsonProperty("v")
    private double visibility;

    // 风向 (度)
    @JsonProperty("wd")
    private int windDirection;

    // 风速 (m/s)
    @JsonProperty("wf")
    private double windSpeed;

    // 24小时累计降水 (mm)
    @JsonProperty("r24h")
    private double precipitation24h;

    // 近1小时降水 (mm)
    @JsonProperty("h01r")
    private double precipitation1h;

    // 近24小时降水 (mm)
    @JsonProperty("h24r")
    private double precipitation24hAlt;  // 注意与 r24h 区分，但值相同

    // 近72小时降水 (mm)
    @JsonProperty("h72r")
    private double precipitation72h;
}
