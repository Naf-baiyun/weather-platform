package com.naf.httphandler.warning;

import com.fasterxml.jackson.core.JsonProcessingException;

import java.io.IOException;

/**
 * 天气预警请求接口
 * 泛型用于指定返回的bean
 */
public interface WarningHttpHandler<T> {

    //发送请求获取预警信息
    String getWarning() throws IOException, InterruptedException;

    //解析预警结果，返回对应的Java对象
    T handleResult(String result) throws JsonProcessingException;


}
