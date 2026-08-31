package com.naf;

import com.naf.utils.HttpClientUtil;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-08-02 下午1:45
 * @Description: 测试请求
 * @Version: 1.0
 */
public class TestWeb {
    @Test
    public void testWeatherWarning() throws IOException, InterruptedException {
        String s = HttpClientUtil.get("https://weather.121.com.cn/data_cache/szWeather/alarm/szAlarm.js?random=1785649368");
        Pattern pattern = Pattern.compile("=\\s*(\\{.*\\})\\s*;", Pattern.DOTALL);
        Matcher matcher = pattern.matcher(s);
        if (matcher.find()) {
            System.out.println(matcher.group(1));
        } else {
            System.out.println("未匹配到 JSON 内容");
        }
    }
}
