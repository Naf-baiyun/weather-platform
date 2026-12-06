package com.naf.core.exception;

/**
 * 绘图业务异常：进程启动失败、超时、Python 退出码非 0、结果解析失败。
 * 退出码 2 时 message 里带 Python stderr 的业务原因（以 [error] 开头），
 * 可直接透传给前端。
 */
public class PlotException extends RuntimeException {

    public PlotException(String message) {
        super(message);
    }

    public PlotException(String message, Throwable cause) {
        super(message, cause);
    }
}
