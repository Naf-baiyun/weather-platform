<script setup>
import { ref } from 'vue'

const backendOk = ref(null)

// 后端连通性检查：后端还没有 Controller，404/失败均视为未就绪，不报错
async function checkBackend() {
  try {
    const res = await fetch('/api/health')
    backendOk.value = res.ok
  } catch {
    backendOk.value = false
  }
}

const modules = [
  {
    title: '数值预报绘图',
    desc: 'ECMWF / GFS 地图产品，多时效出图（Java 调 Python plot.py）',
    tag: '后端已有服务，待接 Controller',
  },
  {
    title: 'EC 集合预报',
    desc: 'enfo 50 成员单站时序图：成员细线 + 分位带 + 中位数 + 确定性对比线',
    tag: 'plotType=ensemble，point 单站',
  },
  {
    title: '天气预警',
    desc: '深圳气象预警信息接入（application.yml weather.warning.szmb）',
    tag: '待开发',
  },
]
</script>

<template>
  <div class="page">
    <header class="header">
      <h1>天气平台</h1>
      <button class="check-btn" @click="checkBackend">检查后端连接</button>
      <span v-if="backendOk === true" class="dot ok">后端已连通</span>
      <span v-else-if="backendOk === false" class="dot bad">后端未就绪（:1024）</span>
    </header>

    <main class="main">
      <p class="lead">
        前端骨架已就绪（Vue 3 + Vite）。开发模式下 <code>/api</code> 自动代理到
        Spring Boot <code>localhost:1024</code>，后端补上 Controller 后即可联调。
      </p>

      <div class="grid">
        <article v-for="m in modules" :key="m.title" class="card">
          <h2>{{ m.title }}</h2>
          <p>{{ m.desc }}</p>
          <span class="tag">{{ m.tag }}</span>
        </article>
      </div>
    </main>
  </div>
</template>

<style scoped>
.page {
  min-height: 100vh;
}
.header {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 18px 32px;
  background: var(--card);
  border-bottom: 1px solid var(--border);
}
.header h1 {
  font-size: 20px;
  color: var(--primary);
}
.check-btn {
  margin-left: auto;
  padding: 6px 14px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: var(--card);
  color: var(--primary);
  cursor: pointer;
}
.check-btn:hover {
  background: var(--bg);
}
.dot {
  font-size: 13px;
}
.dot.ok {
  color: #2e7d32;
}
.dot.bad {
  color: #c0392b;
}
.main {
  max-width: 960px;
  margin: 0 auto;
  padding: 32px 24px;
}
.lead {
  color: var(--muted);
  margin-bottom: 24px;
  line-height: 1.8;
}
code {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 1px 6px;
  font-size: 13px;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 16px;
}
.card {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 20px;
}
.card h2 {
  font-size: 16px;
  color: var(--primary);
  margin-bottom: 8px;
}
.card p {
  font-size: 14px;
  color: var(--muted);
  line-height: 1.7;
  margin-bottom: 12px;
}
.tag {
  display: inline-block;
  font-size: 12px;
  color: var(--primary);
  background: var(--primary-light);
  border-radius: 10px;
  padding: 2px 10px;
  opacity: 0.85;
}
</style>
