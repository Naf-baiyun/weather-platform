package com.naf.core.exception;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-12-13 上午10:54
 * @Description: Python相关异常
 * @Version: 1.0
 */
public class PythonException extends Exception{
    public PythonException(String message) {
        super(message);
    }

    public PythonException(String message, Throwable cause) {
        super(message, cause);
    }
}
