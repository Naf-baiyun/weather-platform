package com.naf;

import com.naf.constant.WeatherWaringConstant;
import com.naf.utils.HttpClientUtil;
import org.junit.jupiter.api.Test;

import java.io.IOException;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-08-02 下午1:45
 * @Description: 测试请求
 * @Version: 1.0
 */
public class TestWeb {
    @Test
    public void testWeatherWaring() throws IOException, InterruptedException {
        String s = HttpClientUtil.get("https://weather.121.com.cn/data_cache/szWeather/alarm/szAlarm.js?random=1785649368");
        String substring = s.substring(s.indexOf("=") + 1, s.lastIndexOf(";"));
        System.out.println(substring);
    }
}
