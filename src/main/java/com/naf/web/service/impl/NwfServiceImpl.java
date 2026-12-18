package com.naf.web.service.impl;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.naf.core.enums.RedisKeyEnum;
import com.naf.core.utils.PlotPaths;
import com.naf.web.service.NwfService;
import jakarta.annotation.Resource;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

/**
 * 数值预报元数据服务：读 DataBootStrap 缓存的 capabilities，适配成前端 forecast.js 的契约。
 */
@Service
public class NwfServiceImpl implements NwfService {

    private static final Logger log = LoggerFactory.getLogger(NwfServiceImpl.class);

    /** 机构简称：capabilities 只有 name，前端还需要 short。 */
    private static final Map<String, String> SOURCE_SHORT = Map.of(
            "ecmwf", "欧洲中期天气预报中心",
            "gfs", "美国全球预报系统");

    /** 色标族分组顺序（前端产品下拉的分组依据）；未列出的 family 归到末尾。 */
    private static final List<String> FAMILY_ORDER = List.of(
            "temperature", "wind10", "precip", "snow", "pressure", "humidity",
            "cape", "anomaly", "radar", "phase", "diagnostic", "track");

    @Resource
    private StringRedisTemplate stringRedisTemplate;

    @Resource
    private ObjectMapper objectMapper;

    @Resource
    private PlotPaths plotPaths;

    @Override
    public void getResource() {
        Object models = stringRedisTemplate.opsForValue().get(RedisKeyEnum.MODELS.getKey());
        log.debug("已缓存机构清单：{}", models == null ? "空" : "非空");
    }

    @Override
    public List<Map<String, Object>> getSources() {
        JsonNode sources = readArray(RedisKeyEnum.MODELS);
        List<Map<String, Object>> result = new ArrayList<>();
        for (JsonNode node : sources) {
            Map<String, Object> item = new LinkedHashMap<>();
            String id = text(node, "id");
            item.put("id", id);
            item.put("name", text(node, "name"));
            item.put("short", SOURCE_SHORT.getOrDefault(id, ""));
            List<String> resolutions = new ArrayList<>();
            JsonNode res = node.get("resolutions");
            if (res != null && res.isArray()) {
                res.forEach(r -> resolutions.add(r.asText()));
            }
            item.put("resolutions", resolutions);
            result.add(item);
        }
        return result;
    }

    @Override
    public List<Map<String, Object>> getProducts(String source) {
        JsonNode layers = readArray(RedisKeyEnum.PRODUCTS);
        JsonNode items = null;
        // products 是 [{type:map|ensemble|point_series, sources:[{name,items}]}]
        for (JsonNode layer : layers) {
            if (!"map".equals(text(layer, "type"))) continue;
            JsonNode sources = layer.get("sources");
            if (sources == null) continue;
            for (JsonNode s : sources) {
                if (source.equals(text(s, "name"))) {
                    items = s.get("items");
                    break;
                }
            }
        }
        if (items == null || !items.isArray()) return Collections.emptyList();

        // 按 family 分组，保持 FAMILY_ORDER 顺序
        Map<String, List<Map<String, Object>>> grouped = new LinkedHashMap<>();
        for (String family : FAMILY_ORDER) grouped.put(family, new ArrayList<>());
        for (JsonNode item : items) {
            Map<String, Object> product = new LinkedHashMap<>();
            product.put("id", text(item, "id"));
            product.put("name", text(item, "title"));       // capabilities 用 title
            product.put("family", text(item, "family"));
            product.put("description", "");                 // capabilities 无 description
            product.put("minStep", item.path("minStep").asInt(0));
            String family = text(item, "family");
            grouped.computeIfAbsent(family, k -> new ArrayList<>()).add(product);
        }
        List<Map<String, Object>> result = new ArrayList<>();
        grouped.forEach((family, products) -> {
            if (products.isEmpty()) return;
            Map<String, Object> group = new LinkedHashMap<>();
            group.put("name", family);
            group.put("products", products);
            result.add(group);
        });
        return result;
    }

    @Override
    public List<Map<String, Object>> getAreas() {
        JsonNode areas = readArray(RedisKeyEnum.AREAS);
        List<Map<String, Object>> result = new ArrayList<>();
        for (JsonNode node : areas) {
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("id", text(node, "id"));
            item.put("name", text(node, "name"));
            result.add(item);
        }
        return result;
    }

    @Override
    public List<String> getInitTimes(String source, String resolution) {
        // 起报时次只看目录层 output/{source}/{YYYYMMDD}/{HH}z，分辨率在文件名里，无法在此过滤
        Path sourceDir = plotPaths.sourceDir(source);
        if (!Files.isDirectory(sourceDir)) return Collections.emptyList();
        List<String> result = new ArrayList<>();
        try (Stream<Path> dates = Files.list(sourceDir)) {
            for (Path dateDir : dates.filter(Files::isDirectory).toList()) {
                String date = dateDir.getFileName().toString();
                if (!date.matches("\\d{8}")) continue;
                try (Stream<Path> hours = Files.list(dateDir)) {
                    for (Path hourDir : hours.filter(Files::isDirectory).toList()) {
                        String h = hourDir.getFileName().toString();
                        if (h.matches("\\d{2}z")) {
                            result.add(date + h.substring(0, 2));
                        }
                    }
                }
            }
        } catch (IOException e) {
            log.warn("扫描起报时次失败 {}：{}", sourceDir, e.getMessage());
        }
        result.sort(Comparator.reverseOrder());
        return result;
    }

    @Override
    public Map<String, Object> getImages(String source, String resolution, String init,
                                         String area, String product, List<Integer> steps) {
        Map<String, Object> images = new LinkedHashMap<>();
        if (steps == null || init == null || area == null || product == null) return images;
        String resol = resolution == null || resolution.isBlank() ? "0p25" : resolution;
        for (Integer step : steps) {
            if (step == null) continue;
            Path png = plotPaths.pngPath(source, init, area, product, resol, step);
            if (Files.isRegularFile(png)) {
                images.put(String.valueOf(step), plotPaths.url(png));
            }
        }
        return images;
    }

    private JsonNode readArray(RedisKeyEnum key) {
        String json = stringRedisTemplate.opsForValue().get(key.getKey());
        if (json == null || json.isBlank()) return objectMapper.createArrayNode();
        try {
            return objectMapper.readTree(json);
        } catch (Exception e) {
            log.warn("解析缓存 {} 失败：{}", key.getKey(), e.getMessage());
            return objectMapper.createArrayNode();
        }
    }

    private static String text(JsonNode node, String field) {
        JsonNode value = node == null ? null : node.get(field);
        return value == null || value.isNull() ? "" : value.asText();
    }
}
