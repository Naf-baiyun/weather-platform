package com.naf.web.service.impl;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.naf.core.exception.PythonException;
import com.naf.core.utils.PythonUtil;
import com.naf.web.service.SettingsService;
import jakarta.annotation.Resource;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.locks.ReentrantLock;

/**
 * 配色/产品行为设置实现：读写都走 Python，Java 只做参数与响应转换。
 */
@Service
public class SettingsServiceImpl implements SettingsService {

    private static final Logger log = LoggerFactory.getLogger(SettingsServiceImpl.class);
    private final ReentrantLock saveLock = new ReentrantLock();

    @Resource
    private PythonUtil pythonUtil;

    @Resource
    private ObjectMapper objectMapper;

    @Override
    public Map<String, Object> getSettings(String source) {
        try {
            String output = pythonUtil.exec("--describe", "--source", source == null ? "ecmwf" : source);
            Map<String, Object> describe = objectMapper.readValue(
                    output, new TypeReference<Map<String, Object>>() {});
            Map<String, Object> result = new LinkedHashMap<>();
            // 前端只需要 layers（配色编辑）、products（产品行为编辑）、config.palettes（填色色板）
            result.put("layers", describe.get("layers"));
            result.put("products", describe.get("products"));
            Object config = describe.get("config");
            if (config instanceof Map<?, ?> cfg) {
                result.put("palettes", cfg.get("palettes"));
            }
            return result;
        } catch (PythonException | IOException | InterruptedException e) {
            throw new IllegalStateException("读取配色配置失败：" + e.getMessage(), e);
        }
    }

    @Override
    public Map<String, Object> saveSettings(Map<String, Object> patch) {
        saveLock.lock();
        Path tmp = null;
        try {
            tmp = Files.createTempFile("nwp-settings-", ".json");
            Files.writeString(tmp, objectMapper.writeValueAsString(patch), StandardCharsets.UTF_8);
            String output = pythonUtil.exec(
                    "--save-settings", "--source", "ecmwf", "--request-file", tmp.toString());
            return parseResult(output);
        } catch (PythonException | IOException | InterruptedException e) {
            throw new IllegalStateException("保存配色配置失败：" + e.getMessage(), e);
        } finally {
            saveLock.unlock();
            if (tmp != null) {
                try {
                    Files.deleteIfExists(tmp);
                } catch (IOException ignored) {
                    // 临时文件清理失败不影响主流程
                }
            }
        }
    }

    /** 解析 stdout 末行 PLOT_RESULT=<json>。 */
    private Map<String, Object> parseResult(String output) {
        String line = "";
        for (String candidate : output.split("\\R")) {
            if (candidate.startsWith("PLOT_RESULT=")) {
                line = candidate.substring("PLOT_RESULT=".length());
            }
        }
        if (line.isEmpty()) {
            throw new IllegalStateException("Python 未返回 PLOT_RESULT：" + output);
        }
        try {
            Map<String, Object> result = objectMapper.readValue(
                    line, new TypeReference<Map<String, Object>>() {});
            if (!Boolean.TRUE.equals(result.get("ok"))) {
                throw new IllegalStateException(String.valueOf(result.get("error")));
            }
            return result;
        } catch (IOException e) {
            throw new IllegalStateException("解析 PLOT_RESULT 失败：" + line, e);
        }
    }
}
