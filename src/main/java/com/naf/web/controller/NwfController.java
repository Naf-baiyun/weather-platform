package com.naf.web.controller;

import com.naf.web.service.NwfService;
import com.naf.web.service.PreviewService;
import com.naf.web.service.SettingsService;
import jakarta.annotation.Resource;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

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

    @Resource
    private SettingsService settingsService;

    @Resource
    private PreviewService previewService;

    /**
     * 返回模式支持的精度
     */
    @GetMapping("/source")
    public void getSource() {
        log.info("GET /nwp/source 请求进入");
    }

    /** GET /api/nwp/sources —— 机构清单。 */
    @GetMapping("/sources")
    public Map<String, Object> getSources() {
        return wrap(nwfService.getSources());
    }

    /** GET /api/nwp/products?source=ecmwf —— 产品分组清单。 */
    @GetMapping("/products")
    public Map<String, Object> getProducts(@RequestParam(defaultValue = "ecmwf") String source) {
        return wrap(nwfService.getProducts(source));
    }

    /** GET /api/nwp/areas —— 区域清单。 */
    @GetMapping("/areas")
    public Map<String, Object> getAreas() {
        return wrap(nwfService.getAreas());
    }

    /** GET /api/nwp/init-times?source=&resolution= —— 已有图片的起报时次。 */
    @GetMapping("/init-times")
    public Map<String, Object> getInitTimes(
            @RequestParam(defaultValue = "ecmwf") String source,
            @RequestParam(required = false) String resolution) {
        return wrap(nwfService.getInitTimes(source, resolution));
    }

    /** GET /api/nwp/images —— 已生成图片清单。 */
    @GetMapping("/images")
    public Map<String, Object> getImages(
            @RequestParam(defaultValue = "ecmwf") String source,
            @RequestParam(required = false) String resolution,
            @RequestParam String init,
            @RequestParam String area,
            @RequestParam String product,
            @RequestParam(required = false) String steps) {
        List<Integer> stepList = new ArrayList<>();
        if (steps != null && !steps.isBlank()) {
            for (String s : steps.split(",")) {
                try {
                    stepList.add(Integer.parseInt(s.trim()));
                } catch (NumberFormatException ignored) {
                    // 非法时效直接忽略，不阻断整批查询
                }
            }
        }
        return wrap(nwfService.getImages(source, resolution, init, area, product, stepList));
    }

    /** GET /api/nwp/settings/colors —— 配色与产品行为清单。 */
    @GetMapping("/settings/colors")
    public Map<String, Object> getColors(@RequestParam(defaultValue = "ecmwf") String source) {
        return wrap(settingsService.getSettings(source));
    }

    /** POST /api/nwp/settings/colors —— 保存配色/产品行为 patch。 */
    @PostMapping("/settings/colors")
    public Map<String, Object> saveColors(@RequestBody Map<String, Object> patch) {
        return wrap(settingsService.saveSettings(patch));
    }

    /** POST /api/nwp/preview —— 用草稿配色临时出图预览（不落盘）。 */
    @PostMapping("/preview")
    public Map<String, Object> preview(@RequestBody Map<String, Object> body) {
        return wrap(previewService.preview(body));
    }

    private static Map<String, Object> wrap(Object data) {
        Map<String, Object> response = new LinkedHashMap<>();
        response.put("code", 0);
        response.put("message", "success");
        response.put("data", data);
        return response;
    }
}
