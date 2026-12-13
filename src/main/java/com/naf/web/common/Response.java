package com.naf.web.common;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-12-06 下午2:41
 * @Description: 响应对象
 * @Version: 1.0
 */
public class Response<T> {

    private String code;

    private String message;

    private T data;

    public String getCode() {
        return code;
    }

    public Response<T> setCode(String code) {
        this.code = code;
        return this;
    }

    public String getMessage() {
        return message;
    }

    public Response<T> setMessage(String message) {
        this.message = message;
        return this;
    }

    public T getData() {
        return data;
    }

    public Response<T> setData(T data) {
        this.data = data;
        return this;
    }
}
