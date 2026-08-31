package com.naf.httphandler.warning;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.naf.bean.warning.SzmbWeatherWarning;
import com.naf.bean.warning.SzmbWeatherWarningResponse;
import com.naf.bean.warning.WeatherWarning;
import com.naf.constant.WeatherWarningConstant;
import com.naf.utils.HttpClientUtil;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-08-02 下午2:33
 * @Description: 深圳天气预警处理器
 * @Version: 1.0
 */
@Component
public class SzmbHttpWarningHandler implements WarningHttpHandler<List<SzmbWeatherWarning>>{

    @Autowired
    private ObjectMapper objectMapper;

    @Value("${weather.warning.szmb}")
    private String szmbWarningApi;

    /**
     * 匹配 JSONP 返回内容，捕获分组 1 为被赋值给变量的 JSON 对象。
     * 形如：varSZ121_AlarmInfo = {...};
     */
    private static final Pattern JSONP_PATTERN = Pattern.compile("=\\s*(\\{.*\\})\\s*;", Pattern.DOTALL);


    @Override
    public String getWarning() throws IOException, InterruptedException {
        return HttpClientUtil.get(szmbWarningApi);
    }

    @Override
    public List<SzmbWeatherWarning> handleResult(String result) throws JsonProcessingException {
        Matcher matcher = JSONP_PATTERN.matcher(result);
        if (!matcher.find()) {
            throw new IllegalArgumentException("返回内容不符合 JSONP 格式，无法解析出 JSON 数据");
        }
        String json = matcher.group(1);
        SzmbWeatherWarningResponse warningRoot = objectMapper.readValue(json, SzmbWeatherWarningResponse.class);
        return warningRoot.getSubAlarm();
    }
}
