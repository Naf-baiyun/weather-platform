package com.naf.web.init;

import com.naf.core.enums.PyCommandEnum;
import com.naf.core.plot.Capabilities;
import com.naf.core.utils.PythonUtil;
import jakarta.annotation.PostConstruct;
import jakarta.annotation.Resource;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.stereotype.Component;

import java.io.IOException;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-12-06 下午3:24
 * @Description: 数据初始化服务
 * @Version: 1.0
 */
@Component
public class DataInitService {

    private static final Logger log = LoggerFactory.getLogger(DataInitService.class);

    @Resource
    private PythonUtil pythonUtil;

    @Resource
    private RedisTemplate<String, Object> redisTemplate;

    @PostConstruct
    public void init() {
        long start = System.currentTimeMillis();
        log.info("数值预报数据初始化开始");
        try {
            //1.初始化数值需要的内容
            initNwf();
            log.info("数值预报数据初始化完成，耗时 {}ms", System.currentTimeMillis() - start);
        } catch (Exception e) {
            // 初始化失败不阻断启动，但必须留痕：capabilities/起报时次等元数据将不可用
            log.error("数值预报数据初始化失败", e);
        }
    }

    private void initNwf() throws IOException, InterruptedException {
        // 1. 调用接口拉去数值
        String result = pythonUtil.exec(PyCommandEnum.CAPABILITIES.getName());
        Capabilities.fromPlotOutput(result);
    }
}
