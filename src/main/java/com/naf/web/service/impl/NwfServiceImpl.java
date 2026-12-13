package com.naf.web.service.impl;

import com.naf.core.enums.RedisKeyEnum;
import com.naf.web.service.NwfService;
import jakarta.annotation.Resource;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.stereotype.Service;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-12-06 下午2:48
 * @Description: 数值服务实现类
 * @Version: 1.0
 */
@Service
public class NwfServiceImpl implements NwfService {

    private static final Logger log = LoggerFactory.getLogger(NwfServiceImpl.class);

    @Resource
    private RedisTemplate redisTemplate;

    @Override
    public void getResource() {
        Object models = redisTemplate.opsForValue().get(RedisKeyEnum.MODELS.getKey());


    }
}
