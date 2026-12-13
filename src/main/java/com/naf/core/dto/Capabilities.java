package com.naf.core.dto;

import java.util.List;

import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * `python plot.py --capabilities` 能力快照的 Java 映射。
 *
 * <p>字段与 Python 端保持 snake→camel 一致，由调用方自行解析 JSON；
 * 子结构见同包 SourceInfo / AreaInfo / ProductLayer / ProductSource /
 * ProductInfo / IntRange。</p>
 */
public class Capabilities {

    @JsonProperty("sources")
    private List<SourceInfo> sources;

    @JsonProperty("areas")
    private List<AreaInfo> areas;

    @JsonProperty("products")
    private List<ProductLayer> products;

    @JsonProperty("basemaps")
    private List<String> basemaps;

    @JsonProperty("dpi")
    private IntRange dpi;

    @JsonProperty("gifInterval")
    private IntRange gifInterval;

    @JsonProperty("members")
    private IntRange members;

    @JsonProperty("plotTypes")
    private List<String> plotTypes;

    @JsonProperty("basins")
    private List<String> basins;

    public List<SourceInfo> getSources() { return sources; }

    public void setSources(List<SourceInfo> sources) { this.sources = sources; }

    public List<AreaInfo> getAreas() { return areas; }

    public void setAreas(List<AreaInfo> areas) { this.areas = areas; }

    public List<ProductLayer> getProducts() { return products; }

    public void setProducts(List<ProductLayer> products) { this.products = products; }

    public List<String> getBasemaps() { return basemaps; }

    public void setBasemaps(List<String> basemaps) { this.basemaps = basemaps; }

    public IntRange getDpi() { return dpi; }

    public void setDpi(IntRange dpi) { this.dpi = dpi; }

    public IntRange getGifInterval() { return gifInterval; }

    public void setGifInterval(IntRange gifInterval) { this.gifInterval = gifInterval; }

    public IntRange getMembers() { return members; }

    public void setMembers(IntRange members) { this.members = members; }

    public List<String> getPlotTypes() { return plotTypes; }

    public void setPlotTypes(List<String> plotTypes) { this.plotTypes = plotTypes; }

    public List<String> getBasins() { return basins; }

    public void setBasins(List<String> basins) { this.basins = basins; }

    @Override
    public String toString() {
        return "Capabilities{sources=" + sources + ", areas=" + areas + ", products=" + products
                + ", basemaps=" + basemaps + ", dpi=" + dpi + ", gifInterval=" + gifInterval
                + ", members=" + members + ", plotTypes=" + plotTypes + ", basins=" + basins + "}";
    }
}
