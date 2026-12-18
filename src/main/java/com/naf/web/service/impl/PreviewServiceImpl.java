package com.naf.web.service.impl;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.naf.core.dto.PlotRequest;
import com.naf.core.exception.PythonException;
import com.naf.core.utils.PlotPaths;
import com.naf.core.utils.PythonUtil;
import com.naf.web.service.PreviewService;
import jakarta.annotation.Resource;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 调色预览实现：把前端草稿颜色作为 customConfig，走一次 preview=true 的 Python 出图，
 * 图片写到 output/_preview 隔离目录，不修改 color.json / product.json，也不影响时效小圈。
 */
@Service
public class PreviewServiceImpl implements PreviewService {

    private static final Logger log = LoggerFactory.getLogger(PreviewServiceImpl.class);

    @Resource
    private PythonUtil pythonUtil;

    @Resource
    private ObjectMapper objectMapper;

    @Resource
    private PlotPaths plotPaths;

    @Override
    public Map<String, Object> preview(Map<String, Object> body) {
        Path tmp = null;
        try {
            PlotRequest req = new PlotRequest()
                    .source(str(body, "source", "ecmwf"))
                    .product(str(body, "product", "t2m"))
                    .init(str(body, "init", null))
                    .area(str(body, "area", "china"))
                    .resol(str(body, "resolution", "0p1"))
                    .offline(true);                       // 预览走缓存数据，避免联网拖慢
            int step = intVal(body.get("step"), 24);
            req.steps(List.of(step));
            Object custom = body.get("customConfig");
            if (custom instanceof Map<?, ?>) {
                req.customConfig(castMap(custom));
            }
            Map<String, Object> payload = req.toMap();
            payload.put("preview", true);

            tmp = Files.createTempFile("nwp-preview-", ".json");
            Files.writeString(tmp, objectMapper.writeValueAsString(payload), StandardCharsets.UTF_8);
            String output = pythonUtil.exec("--request-file", tmp.toString());
            Map<String, Object> result = parseResult(output);
            String png = str(result, "png", "");
            if (png.isEmpty()) {
                throw new IllegalStateException("预览出图未返回图片路径：" + output);
            }
            Map<String, Object> out = new LinkedHashMap<>();
            out.put("image", plotPaths.url(Path.of(png)));
            return out;
        } catch (PythonException | IOException | InterruptedException e) {
            throw new IllegalStateException("预览出图失败：" + e.getMessage(), e);
        } finally {
            if (tmp != null) {
                try {
                    Files.deleteIfExists(tmp);
                } catch (IOException ignored) {
                    // 临时文件清理失败不影响主流程
                }
            }
        }
    }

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

    @SuppressWarnings("unchecked")
    private static Map<String, Object> castMap(Object value) {
        return (Map<String, Object>) value;
    }

    private static String str(Map<String, Object> body, String key, String def) {
        Object v = body.get(key);
        return v == null ? def : String.valueOf(v);
    }

    private static int intVal(Object value, int def) {
        if (value == null) return def;
        try {
            return Integer.parseInt(String.valueOf(value));
        } catch (NumberFormatException e) {
            return def;
        }
    }
}
