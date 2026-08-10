package com.naf.httphandler.weathercurrent;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.naf.bean.rtweather.SzmbRTWeather;
import com.naf.bean.warning.SzmbWeatherWarningRoot;
import com.naf.constant.SignConstant;
import com.naf.utils.HttpClientUtil;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.io.IOException;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-08-08 下午3:21
 * @Description: 深圳天气实况请求
 * @Version: 1.0
 */
@Component
public class SzmbRTWeatherHttpHandler implements WeatherHttpHandler<SzmbRTWeather> {

    @Autowired
    private ObjectMapper objectMapper;

    @Value("${weather.real-time-weather.szmb}")
    private String realTimeWeatherUrl;



    @Override
    public String getWeather() throws IOException, InterruptedException {
        return HttpClientUtil.get(realTimeWeatherUrl);
    }

    @Override
    public SzmbRTWeather handleResult(String result) throws JsonProcessingException {
        String substring = result.substring(result.indexOf(SignConstant.EQUALS_SIGN) + 1, result.lastIndexOf(SignConstant.SEMICOLON));
        return objectMapper.readValue(substring, SzmbRTWeather.class);
    }
}
