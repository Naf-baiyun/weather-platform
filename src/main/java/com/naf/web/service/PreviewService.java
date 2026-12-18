package com.naf.web.service;

import java.util.Map;

/** 调色预览：用草稿配色临时出图（不落盘配置），返回预览图 URL。 */
public interface PreviewService {

    /** body: {source,resolution,init,area,product,step,customConfig} → {image: "/plot-output/_preview/..."} */
    Map<String, Object> preview(Map<String, Object> body);
}
