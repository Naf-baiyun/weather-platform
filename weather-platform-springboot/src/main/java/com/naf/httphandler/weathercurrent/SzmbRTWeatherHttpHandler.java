package com.naf.httphandler.weathercurrent;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.naf.bean.rtweather.SzmbRealTimeWeather;
import com.naf.bean.warning.SzmbWeatherWarningResponse;
import com.naf.utils.HttpClientUtil;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-08-08 下午3:21
 * @Description: 深圳天气实况请求
 * @Version: 1.0
 */
@Component
public class SzmbRTWeatherHttpHandler implements WeatherHttpHandler<SzmbRealTimeWeather> {

    @Autowired
    private ObjectMapper objectMapper;

    @Value("${weather.real-time-weather.szmb}")
    private String realTimeWeatherUrl;

    /**
     * 匹配 JSONP 返回内容，捕获分组 1 为被赋值给变量的 JSON 对象。
     * 形如：varSzOssmo = {...};
     */
    private static final String JSONP_REGEX = "=\\s*(\\{.*\\})\\s*;";
    private static final Pattern JSONP_PATTERN = Pattern.compile(JSONP_REGEX, Pattern.DOTALL);



    @Override
    public String getWeather() throws IOException, InterruptedException {
        return HttpClientUtil.get(realTimeWeatherUrl);
    }

    @Override
    public SzmbRealTimeWeather handleResult(String result) throws JsonProcessingException {
        Matcher matcher = JSONP_PATTERN.matcher(result);
        if (!matcher.find()) {
            throw new IllegalArgumentException("返回内容不符合 JSONP 格式，无法解析出 JSON 数据");
        }
        String json = matcher.group(1);
        return objectMapper.readValue(json, SzmbRealTimeWeather.class);
    }
}
