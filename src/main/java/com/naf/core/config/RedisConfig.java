/*
package com.naf.core.config;

import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.serializer.GenericJackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.StringRedisSerializer;
import org.springframework.stereotype.Component;

*/
/**
 * @Author: 楷宁
 * @CreateTime: 2026-12-06 下午3:22
 * @Description: redis配置
 * @Version: 1.0
 *//*

@Component
public class RedisConfig {
    @Bean
    public RedisTemplate<String, Object> redisTemplate(
            RedisConnectionFactory factory) {
        RedisTemplate<String, Object> template = new RedisTemplate<>();
        template.setConnectionFactory(factory);

        // Key 用字符串序列化
        StringRedisSerializer stringSer = new StringRedisSerializer();
        // Value 用 JSON，可读、跨语言
        GenericJackson2JsonRedisSerializer jsonSer =
                new GenericJackson2JsonRedisSerializer();

        template.setKeySerializer(stringSer);
        template.setHashKeySerializer(stringSer);
        template.setValueSerializer(jsonSer);
        template.setHashValueSerializer(jsonSer);

        template.afterPropertiesSet();
        return template;
    }
}
*/
