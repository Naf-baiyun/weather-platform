package com.naf.bean.rtweather;

public interface RealTimeWeather {
    /**
     * 获取观测时间字符串，格式通常为 "yyyy-MM-dd HH:mm"
     */
    String getDate();

    /**
     * 获取本站气压 (hPa)
     */
    double getPressure();

    /**
     * 获取当前气温 (°C)
     */
    double getTemperature();

    /**
     * 获取当日最高气温 (°C)
     */
    double getMaxTemperature();

    /**
     * 获取当日最低气温 (°C)
     */
    double getMinTemperature();

    /**
     * 获取相对湿度 (%)
     */
    int getHumidity();

    /**
     * 获取能见度 (km)
     */
    double getVisibility();

    /**
     * 获取风向 (度)，0°=北，90°=东，180°=南，270°=西
     */
    int getWindDirection();

    /**
     * 获取风速 (m/s)
     */
    double getWindSpeed();

    /**
     * 获取近1小时累计降水量 (mm)
     */
    double getPrecipitation1h();

    /**
     * 获取近24小时累计降水量 (mm)
     */
    double getPrecipitation24h();

    /**
     * 获取近72小时累计降水量 (mm)
     */
    double getPrecipitation72h();

}
