package com.naf.web.service.imp;

import com.naf.web.service.NwfService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-12-06 下午2:48
 * @Description: 数值服务实现类
 * @Version: 1.0
 */
@Service
public class NvfServiceImpl implements NwfService {

    private static final Logger log = LoggerFactory.getLogger(NvfServiceImpl.class);

    @Override
    public void getResource() {
        log.info("获取数值预报资源");
    }
}
