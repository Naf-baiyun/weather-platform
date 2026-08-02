package com.weather;

import javafx.application.Application;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.ConfigurableApplicationContext;

/**
 * 应用主入口 - 启动 Spring Boot 后端，然后启动 JavaFX 前端
 */
@SpringBootApplication
public class WeatherApplication {

    private static ConfigurableApplicationContext springContext;

    public static void main(String[] args) {
        // 在后台线程启动 Spring Boot
        new Thread(() -> {
            springContext = SpringApplication.run(WeatherApplication.class, args);
        }).start();

        // 在主线程启动 JavaFX 界面
        //Application.launch(WeatherFxApp.class, args);
    }

    public static ConfigurableApplicationContext getSpringContext() {
        return springContext;
    }
}