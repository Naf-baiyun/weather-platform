package com.naf.core.config;

import com.naf.core.utils.PlotPaths;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

/**
 * 把 python/output 挂到 /plot-output/**，替代 vite 开发期的临时中间件。
 * 生产环境由 Spring Boot 直接提供 PNG / GIF 静态文件。
 */
@Configuration
public class PlotOutputConfig implements WebMvcConfigurer {

    private final PlotPaths plotPaths;

    public PlotOutputConfig(PlotPaths plotPaths) {
        this.plotPaths = plotPaths;
    }

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        String location = "file:" + plotPaths.outputRoot().toString()
                .replace('\\', '/') + "/";
        registry.addResourceHandler("/plot-output/**")
                .addResourceLocations(location);
    }
}
