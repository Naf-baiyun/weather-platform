package com.naf.web.service;

import java.util.List;
import java.util.Map;

public interface NwfService {

    void getResource();

    /** GET /nwp/sources —— 机构清单（含简称与分辨率）。 */
    List<Map<String, Object>> getSources();

    /** GET /nwp/products?source= —— 产品分组清单（按 family 分组）。 */
    List<Map<String, Object>> getProducts(String source);

    /** GET /nwp/areas —— 区域清单。 */
    List<Map<String, Object>> getAreas();

    /** GET /nwp/init-times?source=&resolution= —— 已有图片的起报时次（降序 yyyyMMddHH）。 */
    List<String> getInitTimes(String source, String resolution);

    /** GET /nwp/images —— 已生成图片 {step: /plot-output/...}。 */
    Map<String, Object> getImages(String source, String resolution, String init,
                                  String area, String product, List<Integer> steps);
}
