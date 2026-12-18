package com.naf.core.utils;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.annotation.PostConstruct;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 出图路径工具：读 python/config/paths.json，与 Python 的 core/paths.py 共用同一套模板。
 *
 * <p>token 按语义生成（initDate=8 位、initHour=2 位、forecastStep=f%03d），
 * 这里只做占位符替换，不解析格式串。模板规则变更只需改 paths.json，两端同步生效。</p>
 */
@Component
public class PlotPaths {

    private static final Logger log = LoggerFactory.getLogger(PlotPaths.class);

    @Value("${weather.plot.path-config}")
    private String pathConfig;

    @Value("${weather.plot.plot-path}")
    private String plotPath;

    private final ObjectMapper objectMapper;
    private JsonNode config;
    private Path pythonRoot;
    private String root;
    private String urlPrefix;
    private String dirTemplate;
    private String pngTemplate;

    public PlotPaths(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @PostConstruct
    public void init() throws IOException {
        Path cfgPath = Path.of(pathConfig).toAbsolutePath().normalize();
        if (!Files.exists(cfgPath)) {
            throw new IOException("缺少出图路径配置 " + cfgPath);
        }
        config = objectMapper.readTree(Files.readString(cfgPath));
        root = require("root");
        urlPrefix = require("urlPrefix");
        dirTemplate = require("dirTemplate");
        pngTemplate = require("pngTemplate");
        pythonRoot = Path.of(plotPath).toAbsolutePath().normalize().getParent();
        log.info("出图路径配置已加载：{}，pythonRoot={}", cfgPath, pythonRoot);
    }

    private String require(String key) throws IOException {
        JsonNode node = config.get(key);
        if (node == null || !node.isTextual() || node.asText().isBlank()) {
            throw new IOException("paths.json 缺少字符串字段 " + key);
        }
        return node.asText();
    }

    /** 数据源 → 文件名前缀（ecmwf=ifs / gfs=gfs），默认 ifs。 */
    public String prefix(String source) {
        JsonNode map = config.get("prefixBySource");
        if (map != null && map.hasNonNull(source)) return map.get(source).asText();
        return "ifs";
    }

    /** 出图根目录：python/{root}（即 /plot-output 映射的目标）。 */
    public Path outputRoot() {
        return pythonRoot.resolve(root).normalize();
    }

    /** 数据源根目录：python/{root}/{source}。 */
    public Path sourceDir(String source) {
        return outputRoot().resolve(source).normalize();
    }

    /** 出图目录：python/{root}/{source}/{initDate}/{initHour}z/{area}/{product}。 */
    public Path productDir(String source, String init, String area, String product) {
        Map<String, String> t = baseTokens(source, init, area, product);
        return pythonRoot.resolve(render(dirTemplate, t)).normalize();
    }

    /** PNG 文件名：{prefix}_{initDate}_{initHour}UTC_{forecastStep}_{product}_{area}_{resol}.png。 */
    public String pngName(String source, String init, String area, String product,
                          String resol, int step) {
        Map<String, String> t = baseTokens(source, init, area, product);
        t.put("forecastStep", String.format("f%03d", step));
        t.put("resol", resol);
        t.put("prefix", prefix(source));
        return render(pngTemplate, t);
    }

    /** 某时效的 PNG 物理路径。 */
    public Path pngPath(String source, String init, String area, String product,
                        String resol, int step) {
        return productDir(source, init, area, product)
                .resolve(pngName(source, init, area, product, resol, step));
    }

    /** 物理路径 → 前端 URL：/plot-output/ 相对 python/output 的部分。 */
    public String url(Path absolutePath) {
        Path outputRoot = pythonRoot.resolve(root).normalize();
        String rel = outputRoot.relativize(absolutePath.toAbsolutePath().normalize())
                .toString().replace('\\', '/');
        return urlPrefix + "/" + rel;
    }

    /** 由前端 init(yyyyMMddHH) 生成 date/hour token。 */
    private Map<String, String> baseTokens(String source, String init, String area, String product) {
        Map<String, String> t = new LinkedHashMap<>();
        String value = init == null ? "" : init.replaceAll("\\D", "");
        if (value.length() < 10) {
            throw new IllegalArgumentException("init 需为 yyyyMMddHH，收到 " + init);
        }
        t.put("root", root);
        t.put("source", source);
        t.put("initDate", value.substring(0, 8));
        t.put("initHour", value.substring(8, 10));
        t.put("area", area);
        t.put("product", product);
        t.put("prefix", prefix(source));
        return t;
    }

    private static String render(String template, Map<String, String> tokens) {
        String out = template;
        for (Map.Entry<String, String> e : tokens.entrySet()) {
            out = out.replace("{" + e.getKey() + "}", e.getValue());
        }
        return out;
    }
}
