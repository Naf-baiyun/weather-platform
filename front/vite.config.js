import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const outputRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../python/output')

function plotOutputMiddleware(req, res, next) {
  const rel = decodeURIComponent((req.url || '').split('?')[0]).replace(/^\/+/, '')
  if (!rel) return next()

  const filePath = path.resolve(outputRoot, rel)
  if (filePath !== outputRoot && !filePath.startsWith(outputRoot + path.sep)) return next()
  if (!fs.existsSync(filePath) || !fs.statSync(filePath).isFile()) return next()

  const ext = path.extname(filePath).toLowerCase()
  res.setHeader('Content-Type', ext === '.gif' ? 'image/gif' : 'image/png')
  fs.createReadStream(filePath).pipe(res)
}

// 开发/预览模式下直接把 python/output 挂到 /plot-output，方便用真实出图做案例展示。
// 生产环境应由后端提供等价的静态图片接口。
function servePlotOutput() {
  return {
    name: 'serve-plot-output',
    configureServer(server) {
      server.middlewares.use('/plot-output', plotOutputMiddleware)
    },
    configurePreviewServer(server) {
      server.middlewares.use('/plot-output', plotOutputMiddleware)
    },
  }
}

// 开发代理：/api 转发到 Spring Boot（application.yml 里 server.port=1024）。
// 后端加 Controller 后，前端统一以 /api 前缀调用，无需关心跨域。
export default defineConfig({
  plugins: [vue(), servePlotOutput()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:1024',
        changeOrigin: true,
        rewrite: (p) => p.replace(/^\/api/, ''),
      },
    },
  },
})
