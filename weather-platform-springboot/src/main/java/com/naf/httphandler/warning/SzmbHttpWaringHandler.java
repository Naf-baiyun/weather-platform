package com.naf.httphandler.warning;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.naf.bean.warning.SzmbWeatherWarning;
import com.naf.bean.warning.SzmbWeatherWarning;
import com.naf.bean.warning.SzmbWeatherWarningRoot;
import com.naf.bean.warning.WeatherWarning;
import com.naf.constant.SignConstant;
import com.naf.constant.WeatherWaringConstant;
import com.naf.utils.HttpClientUtil;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.util.List;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-08-02 下午2:33
 * @Description: 深圳天气预警处理器
 * @Version: 1.0
 */
@Component
public class SzmbHttpWaringHandler implements WaringHttpHandler<List<SzmbWeatherWarning>>{

    @Autowired
    private ObjectMapper objectMapper;

    @Value("${weather.waring.szmb}")
    private String szmbWaringApi;


    @Override
    public String getWarning() throws IOException, InterruptedException {
        return HttpClientUtil.get(szmbWaringApi);
    }

    @Override
    public List<SzmbWeatherWarning> handleResult(String result) throws JsonProcessingException {
        String substring = result.substring(result.indexOf(SignConstant.EQUALS_SIGN) + 1, result.lastIndexOf(SignConstant.SEMICOLON));
        SzmbWeatherWarningRoot warningRoot = objectMapper.readValue(substring, SzmbWeatherWarningRoot.class);
        return warningRoot.getSubAlarm();
    }
}
