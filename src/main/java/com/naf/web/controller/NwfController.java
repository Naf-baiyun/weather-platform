package com.naf.web.controller;

import com.naf.web.service.NwfService;
import jakarta.annotation.Resource;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-12-06 下午2:34
 * @Description: 专为数值预报页服务的controller
 * @Version: 1.0
 */
@RestController
@RequestMapping("/nwp")
public class NwfController {

    private static final Logger log = LoggerFactory.getLogger(NwfController.class);

    @Resource
    private NwfService nwfService;

    /**
     * 返回模式支持的精度
     */
    @GetMapping("/source")
    public void getSource() {
        log.info("GET /nwp/source 请求进入");
    }
}
