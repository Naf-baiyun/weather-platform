package com.naf.plot;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

/**
 * Java 调 Python 绘图的服务（方法传参版）。
 *
 * <p>调用方式：{@link #plot(PlotRequest)} 接收强类型 DTO，内部由 Jackson
 * 序列化成 JSON 字符串，通过 {@code --request} 命令行参数传给
 * {@code plot.py}——不落盘临时文件。Python 端返回
 * {@code PLOT_RESULT=<json>}（stdout 最后一行），解析成 Map 返回，
 * 其中 {@code png}/{@code gifs} 是生成文件的绝对路径。</p>
 *
 * <p>配置（application.yml）：</p>
 * <pre>{@code
 * weather:
 *   plot:
 *     python-exe: D:/python/miniforge3/envs/weather-plot/python.exe   # 绝对路径
 *     python-dir: weather-platform-springboot/python                  # 相对进程启动目录
 *     timeout-minutes: 10
 * }</pre>
 */
@Service
public class PlotService {

    private static final String RESULT_PREFIX = "PLOT_RESULT=";

    @Value("${weather.plot.python-exe}")
    private String pythonExe;

    @Value("${weather.plot.python-dir}")
    private String pythonDir;

    @Value("${weather.plot.timeout-minutes:10}")
    private long timeoutMinutes;

    private final ObjectMapper mapper = new ObjectMapper();

    /**
     * 画图主入口：把请求参数传给 Python，返回 PLOT_RESULT 解析结果。
     * 单图返回含 png；多时效（steps/stepRange）返回 mode=series，含 pngs/gifs；
     * 批量（allProducts/products）返回 mode=batch，含 results。
     */
    public Map<String, Object> plot(PlotRequest request) {
        if (request == null) {
            throw new PlotException("PlotRequest 不能为空");
        }
        String json;
        try {
            json = mapper.writeValueAsString(request.toMap());
        } catch (Exception e) {
            throw new PlotException("绘图请求序列化失败: " + e.getMessage(), e);
        }

        // 工作目录必须是 python/，否则 plot.py 的相对导入会失败
        Path workDir = Path.of(pythonDir).toAbsolutePath().normalize();
        ProcessBuilder pb = new ProcessBuilder(pythonExe, "plot.py", "--request", json);
        pb.directory(workDir.toFile());
        pb.environment().putIfAbsent("PYTHONIOENCODING", "utf-8");
        pb.redirectErrorStream(false);

        Process proc;
        try {
            proc = pb.start();
        } catch (IOException e) {
            throw new PlotException("启动 Python 绘图进程失败: " + e.getMessage(), e);
        }

        // stderr 单独开线程消费，避免缓冲区写满导致子进程卡死
        StringBuilder stdout = new StringBuilder();
        StringBuilder stderr = new StringBuilder();
        Thread errThread = new Thread(() -> readStream(proc.getErrorStream(), stderr));
        errThread.setDaemon(true);
        errThread.start();
        readStream(proc.getInputStream(), stdout);

        boolean finished;
        try {
            finished = proc.waitFor(timeoutMinutes, TimeUnit.MINUTES);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            proc.destroyForcibly();
            throw new PlotException("绘图等待被中断", e);
        }
        if (!finished) {
            proc.destroyForcibly();
            throw new PlotException("绘图超时（超过 " + timeoutMinutes + " 分钟），已强制终止");
        }
        try {
            errThread.join(5_000);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }

        int exit = proc.exitValue();
        if (exit != 0) {
            // 退出码 2 = 业务错误，stderr 以 [error] 开头的行就是原因
            throw new PlotException("绘图失败 exit=" + exit + "\n" + tail(stderr.toString()));
        }
        String resultJson = lastPlotResult(stdout.toString());
        if (resultJson == null) {
            throw new PlotException("未在 stdout 找到 PLOT_RESULT，原始输出：\n" + tail(stdout.toString()));
        }
        try {
            return mapper.readValue(resultJson, new TypeReference<Map<String, Object>>() { });
        } catch (Exception e) {
            throw new PlotException("PLOT_RESULT 解析失败: " + e.getMessage(), e);
        }
    }

    /**
     * 便捷方法：单产品/要素 × 时效区间，可选 GIF 动画。
     * 等价于 {@code plot(new PlotRequest().source(...).elements(...).init(...)
     * .stepStart(...).stepEnd(...).stepInterval(...).area(...).gif(...))}
     */
    public Map<String, Object> plotSeries(String source, List<String> elements, String init,
                                          int stepStart, int stepEnd, int stepInterval,
                                          String area, boolean gif) {
        return plot(new PlotRequest()
                .source(source)
                .elements(elements)
                .init(init)
                .stepStart(stepStart)
                .stepEnd(stepEnd)
                .stepInterval(stepInterval)
                .area(area)
                .gif(gif));
    }

    private static void readStream(InputStream in, StringBuilder target) {
        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(in, StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                target.append(line).append('\n');
            }
        } catch (IOException ignored) {
            // 进程被销毁时流会异常关闭，属于正常路径
        }
    }

    /** 取 stdout 最后一行 PLOT_RESULT=<json> 的 json 部分。 */
    private static String lastPlotResult(String stdout) {
        String result = null;
        for (String line : stdout.split("\n")) {
            if (line.startsWith(RESULT_PREFIX)) {
                result = line.substring(RESULT_PREFIX.length());
            }
        }
        return result;
    }

    /** 错误信息只保留末尾若干字符，避免超长日志。 */
    private static String tail(String text) {
        String trimmed = text.strip();
        return trimmed.length() <= 4_000 ? trimmed
                : "…（截断）" + trimmed.substring(trimmed.length() - 4_000);
    }
}
