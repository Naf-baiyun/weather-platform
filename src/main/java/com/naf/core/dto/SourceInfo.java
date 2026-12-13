package com.naf.core.dto;

import java.util.List;
import java.util.Map;

import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * 数据源（机构）：分辨率与时效口径都按源下发，不做跨源统一。
 *
 * <p>对应 capabilities JSON 中 {@code sources[]} 数组的元素。</p>
 */
public final class SourceInfo {

    private final String id;
    private final String name;
    private final List<String> resolutions;
    private final Map<String, String> resolutionLabels;
    private final String defaultResolution;
    private final Integer defaultStep;
    private final Integer stepInterval;
    private final Integer maxStep;

    @JsonCreator
    public SourceInfo(
            @JsonProperty("id") String id,
            @JsonProperty("name") String name,
            @JsonProperty("resolutions") List<String> resolutions,
            @JsonProperty("resolutionLabels") Map<String, String> resolutionLabels,
            @JsonProperty("defaultResolution") String defaultResolution,
            @JsonProperty("defaultStep") Integer defaultStep,
            @JsonProperty("stepInterval") Integer stepInterval,
            @JsonProperty("maxStep") Integer maxStep) {
        this.id = id;
        this.name = name;
        this.resolutions = resolutions;
        this.resolutionLabels = resolutionLabels;
        this.defaultResolution = defaultResolution;
        this.defaultStep = defaultStep;
        this.stepInterval = stepInterval;
        this.maxStep = maxStep;
    }

    public String getId() { return id; }

    /** 机构显示名（ECMWF IFS / NCEP GFS）。 */
    public String getName() { return name; }

    /** 支持的分辨率编码，如 ["0p1","0p25"]。 */
    public List<String> getResolutions() { return resolutions; }

    /** 分辨率编码 → 中文标签，如 {"0p1":"0.1°"}。 */
    public Map<String, String> getResolutionLabels() { return resolutionLabels; }

    /** 默认分辨率（EC 为 0p25：0p1 数据量 4 倍、发布晚 2h）。 */
    public String getDefaultResolution() { return defaultResolution; }

    /** 不传 step 时的默认时效（小时）。 */
    public Integer getDefaultStep() { return defaultStep; }

    /** 批量时效的默认步长（小时）。 */
    public Integer getStepInterval() { return stepInterval; }

    /** 官方支持的最长时效（小时）；null = 代码层不设限。 */
    public Integer getMaxStep() { return maxStep; }

    @Override
    public String toString() {
        return "SourceInfo{id='" + id + "', name='" + name + "', resolutions=" + resolutions
                + ", resolutionLabels=" + resolutionLabels + ", defaultResolution='" + defaultResolution
                + "', defaultStep=" + defaultStep + ", stepInterval=" + stepInterval
                + ", maxStep=" + maxStep + "}";
    }
}
