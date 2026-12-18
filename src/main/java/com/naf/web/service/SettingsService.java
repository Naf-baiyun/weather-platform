package com.naf.web.service;

import java.util.Map;

/**
 * 数值预报配色/产品行为设置服务。
 */
public interface SettingsService {

    /** 读取当前生效的配色与产品行为（调 plot.py --describe）。 */
    Map<String, Object> getSettings(String source);

    /** 保存配色/产品行为 patch（调 plot.py --save-settings --request-file）。 */
    Map<String, Object> saveSettings(Map<String, Object> patch);
}
