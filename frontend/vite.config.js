import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 开发代理：/api 转发到 Spring Boot（application.yml 里 server.port=1024）。
// 后端加 Controller 后，前端统一以 /api 前缀调用，无需关心跨域。
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:1024',
        changeOrigin: true,
      },
    },
  },
})
