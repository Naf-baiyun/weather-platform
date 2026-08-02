package com.naf.utils;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

/**
 * @Author: 楷宁
 * @CreateTime: 2026-07-10 下午10:36
 * @Description: 客户端类
 * @Version: 1.0
 */
public class HttpClientUtil {

    private static final HttpClient httpClient = HttpClient.newBuilder().build();

    public static HttpClient getHttpClient(){
        return httpClient;
    }

    public static String get(String url) throws IOException, InterruptedException {
        HttpRequest httpRequest = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .GET()
                .build();

        return httpClient.send(httpRequest,HttpResponse.BodyHandlers.ofString()).body();

    }


//    public static void main(String[] args) throws IOException, InterruptedException {
//        String s = get("http://www.nmc.cn/rest/weather?stationid=AhpEU&_=1783694346972");
//        System.out.println(s);
//    }
}
