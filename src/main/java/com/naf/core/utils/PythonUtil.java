package com.naf.core.utils;

import com.naf.core.exception.PythonException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-12-06 下午3:11
 * @Description: 执行脚本工具类
 * @Version: 1.0
 */
@Component
public class PythonUtil {

    private static final Logger log = LoggerFactory.getLogger(PythonUtil.class);

    /** Python 解释器绝对路径（application.yml weather.plot.python-exe）。 */
    @Value("${weather.plot.python-exe}")
    private String pythonExe;

    @Value("${weather.plot.plot-path}")
    private String plotPath;


    /**
     * 同步执行一个 Python 脚本（stderr 并入 stdout，UTF-8 解码）。
     *
     * @param args 传给脚本的参数（如 --capabilities，或 --save-settings --request-file xxx.json）
     * @return 脚本完整输出
     */
    public String exec(String... args) throws IOException, InterruptedException, PythonException {
        long start = System.currentTimeMillis();

        java.util.List<String> command = new java.util.ArrayList<>();
        command.add(pythonExe);
        command.add(plotPath);
        command.addAll(java.util.Arrays.asList(args));
        ProcessBuilder pb = new ProcessBuilder(command);
        pb.redirectErrorStream(true);                 // stderr 并到 stdout，一个线程读
        Process p = pb.start();

        // 必须在 waitFor 之前把输出读干净，否则管道缓冲区写满子进程会卡死
        String output = new String(p.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        int code = p.waitFor();
        long cost = System.currentTimeMillis() - start;

        if (code != 0) {
            log.error("Python 脚本执行失败：exitCode={}，耗时 {}ms，输出：{}", code, cost, output);
            throw new PythonException("脚本失败: " + output);
        }
        log.info("Python 脚本执行完成：exitCode=0，耗时 {}ms", cost);
        return output;
    }
}
