package com.naf;

import com.naf.bean.rtweather.SzmbRTWeather;
import com.naf.bean.warning.SzmbWeatherWarning;
import com.naf.httphandler.warning.SzmbHttpWaringHandler;
import com.naf.httphandler.weathercurrent.SzmbRTWeatherHttpHandler;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import java.io.IOException;
import java.util.List;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-08-02 下午2:38
 * @Description: 专门测试SpringBoot环境下的web请求
 * @Version: 1.0
 */
@SpringBootTest
public class TestWebSpringBoot {

    @Autowired
    private SzmbHttpWaringHandler szmbHttpWaringHandler;

    @Autowired
    private SzmbRTWeatherHttpHandler szmbRTWeatherHttpHandler;

    @Test
    public void TestSzmbWaring() throws IOException, InterruptedException {
        List<SzmbWeatherWarning> szmbWeatherWarnings =
                szmbHttpWaringHandler.handleResult(szmbHttpWaringHandler.getWarning());

        for (SzmbWeatherWarning sb : szmbWeatherWarnings){
            System.out.println(sb);
        }
    }

    @Test
    public void testRTWeather() throws IOException, InterruptedException {
        String weather = szmbRTWeatherHttpHandler.getWeather();
        SzmbRTWeather szmbRTWeather = szmbRTWeatherHttpHandler.handleResult(weather);
        System.out.println(szmbRTWeather);
    }
}
