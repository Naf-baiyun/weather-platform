package com.naf.web.bootstrap;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.naf.core.enums.PyCommandEnum;
import com.naf.core.dto.Capabilities;
import com.naf.core.enums.RedisKeyEnum;
import com.naf.core.exception.PythonException;
import com.naf.core.utils.PythonUtil;
import jakarta.annotation.PostConstruct;
import jakarta.annotation.Resource;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

import java.io.IOException;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-12-06 下午3:24
 * @Description: 数据初始化服务
 * @Version: 1.0
 */
@Component
public class DataBootStrap {

    private static final Logger log = LoggerFactory.getLogger(DataBootStrap.class);

    /** 共享 mapper：忽略 Python 端新增字段，存取都用它。 */
    private static final ObjectMapper OBJECT_MAPPER = new ObjectMapper()
            .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false);

    @Resource
    private PythonUtil pythonUtil;

    @Resource
    private StringRedisTemplate stringRedisTemplate;

    @PostConstruct
    public void init() throws PythonException, IOException, InterruptedException {
        long start = System.currentTimeMillis();
        log.debug("数值预报数据初始化开始");
        try {
            //1.初始化数值需要的内容
            initNwf();
            log.debug("数值预报数据初始化完成，耗时 {}ms", System.currentTimeMillis() - start);
        } catch (Exception e) {
            log.error("数值预报数据初始化失败");
            throw e;
        }
    }

    private void initNwf() throws PythonException, IOException, InterruptedException {
        // 1. 调用接口拉取数值能力快照，自行解析
        String result = pythonUtil.exec(PyCommandEnum.CAPABILITIES.getName());
        Capabilities capabilities = OBJECT_MAPPER.readValue(result, Capabilities.class);
        // 2. 机构清单转 JSON 字符串存 Redis（StringRedisTemplate 只能存 String）
        String json = OBJECT_MAPPER.writeValueAsString(capabilities.getSources());
        stringRedisTemplate.opsForValue().set(RedisKeyEnum.MODELS.getKey(), json);
    }
}
