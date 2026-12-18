/**
 * 数值预报（NWP, Numerical Weather Prediction）前端 API 模块。
 *
 * 后端（Spring Boot :1024）接口规范见文件末尾注释。统一响应包装：
 *   成功：HTTP 200 + { "code": 0, "message": "success", "data": <业务数据> }
 *   失败：非 2xx 状态码 + { "code": <与状态码一致>, "message": "<中文提示>", "data": null }
 * 图片一律返回以 /plot-output 开头的相对 URL。
 *
 * Java 未就绪 / 调用失败时，页面回退到 src/data/forecast.js 静态数据。
 */

const BASE = '/api/nwp'

async function request(url, options = {}) {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) {
    let message = `HTTP ${res.status} ${url}`
    let code = res.status
    try {
      const body = await res.json()
      if (body?.message) message = body.message
      if (body?.code) code = body.code
    } catch { /* 非 JSON 错误体时保留默认提示 */ }
    const error = new Error(message)
    error.status = res.status
    error.code = code
    throw error
  }
  if (res.status === 204) return null
  const body = await res.json()
  if (body.code !== 0) throw new Error(body.message || `业务错误 code=${body.code}`)
  return body.data
}

/** init 归一为 yyyyMMddHH（兼容 ISO 字符串与已是 yyyyMMddHH 的值）。 */
export function initToApi(value) {
  if (!value) return ''
  if (!String(value).includes('T')) return String(value)
  const d = new Date(value)
  return `${d.getUTCFullYear()}${String(d.getUTCMonth() + 1).padStart(2, '0')}` +
    `${String(d.getUTCDate()).padStart(2, '0')}${String(d.getUTCHours()).padStart(2, '0')}`
}

/** yyyyMMddHH → ISO 字符串（用于下拉框 v-model）。 */
export function initFromApi(value) {
  const text = String(value)
  if (text.length !== 10) return value
  return `${text.slice(0, 4)}-${text.slice(4, 6)}-${text.slice(6, 8)}T${text.slice(8, 10)}:00:00Z`
}

/** yyyyMMddHH → 下拉框展示文案。 */
export function initLabel(value) {
  const text = initToApi(value)
  if (text.length !== 10) return String(value)
  const hour = Number(text.slice(8, 10))
  const beijing = String((hour + 8) % 24).padStart(2, '0')
  return `${text.slice(0, 4)}-${text.slice(4, 6)}-${text.slice(6, 8)} ${String(hour).padStart(2, '0')}Z（北京 ${beijing}:00）`
}

/** GET /api/nwp/sources → 数据源列表 [{id,name,short,resolutions}] */
export function fetchSources() {
  return request(`${BASE}/sources`)
}

/** GET /api/nwp/products?source=ecmwf → 产品分组 [{name,products:[{id,name,family,description,minStep}]}] */
export function fetchProducts(source) {
  return request(`${BASE}/products?source=${encodeURIComponent(source)}`)
}

/** GET /api/nwp/areas → 预报区域 [{id,name}] */
export function fetchAreas() {
  return request(`${BASE}/areas`)
}

/** GET /api/nwp/init-times?source=&resolution= → 可用起报时次 ["2026120418", ...]（降序） */
export async function fetchInitTimes(source, resolution) {
  const list = await request(
    `${BASE}/init-times?source=${encodeURIComponent(source)}&resolution=${encodeURIComponent(resolution)}`)
  return (list || []).map((item) => ({
    value: initFromApi(item.init || item),
    label: initLabel(item.init || item),
  }))
}

/** GET /api/nwp/images → 已生成图片 { "24": "/plot-output/..." }（缺失的时效键省略） */
export function fetchImages(params) {
  const query = new URLSearchParams({
    source: params.source,
    resolution: params.resolution,
    init: params.init,
    area: params.area,
    product: params.product,
    steps: (params.steps || []).join(','),
  })
  return request(`${BASE}/images?${query.toString()}`)
}

/**
 * POST /api/nwp/render → 触发绘图
 * body: { source, resolution, init, area, product, steps: [24] }
 * data: { images: { "24": "/plot-output/..." }, failedSteps: [] }
 */
export function renderProduct(params) {
  return request(`${BASE}/render`, {
    method: 'POST',
    body: JSON.stringify({
      source: params.source,
      resolution: params.resolution,
      init: params.init,
      area: params.area,
      product: params.product,
      steps: params.steps || [],
    }),
  })
}

/** GET /api/nwp/settings/colors → 配色与产品行为清单 */
export function fetchColorSettings() {
  return request(`${BASE}/settings/colors`)
}

/** POST /api/nwp/settings/colors → 保存配色/产品行为 patch */
export function saveColorSettings(patch) {
  return request(`${BASE}/settings/colors`, {
    method: 'POST',
    body: JSON.stringify(patch),
  })
}

/**
 * POST /api/nwp/preview → 用草稿配色临时出图预览（不落盘）
 * body: { source, resolution, init, area, product, step, customConfig }
 * data: { image: "/plot-output/_preview/..." }
 */
export function previewColor(params) {
  return request(`${BASE}/preview`, {
    method: 'POST',
    body: JSON.stringify(params),
  })
}

/* ============================ 接口规范（Java 端实现） ============================
 *
 * 通用约定
 * 1. 服务端口 1024，前端统一走 /api 前缀（vite dev 已代理，无需 CORS）。
 * 2. 响应统一包装 { code, message, data }，状态码按 HTTP 协议习惯定义
 *    （前端 request() 已按此实现）：
 *      成功：HTTP 200 + { "code": 0, "message": "success", "data": <业务数据> }
 *      失败：非 2xx 状态码
 *            + { "code": <与状态码一致，如 400/404/500/504>,
 *                "message": "<中文提示，可直接展示>", "data": null }
 *      前端判定：HTTP ok 且 code===0 才取 data；其余一律按失败处理。
 *    状态码语义：
 *      200 成功
 *      400 参数错误（缺参 / 格式错 / 取值非法，如 GFS 不支持 0p1）
 *      404 资源不存在（起报时次 / 图片不存在）
 *      405 请求方法不对（GET 打到 POST 接口）
 *      500 后端内部错误（Python 调用失败、进程退出码 2）
 *      504 超时（render 超过约定时长）
 *      401/403/502/503 由框架或网关产生，前端统一按"服务不可用"回退静态数据。
 * 3. 字段命名 camelCase；时间统一 yyyyMMddHH 字符串（UTC 起报时次），不用时间戳
 *    （JS Number 精度/时区问题）。
 * 4. 空值约定：列表字段返回 [] 而不是 null，对象字段返回 {} 而不是 null。
 * 5. 图片 URL 以 /plot-output 开头（Java 静态映射 python/output 目录），
 *    与 vite 开发中间件路径一致，前端无需区分环境。
 * 6. 机构 / 分辨率 / 区域 / 产品清单不要硬编码：Java 启动时执行
 *    `python plot.py --capabilities`，stdout 即纯压缩 JSON（无前缀标记），
 *    的精简能力快照（含 sources[].resolutions、areas[]、products[source][]、
 *    各参数默认值/范围），再装配成本模块的三个元数据接口。
 *
 * 1. GET /api/nwp/sources
 *    成功 data: [{ "id": "ecmwf", "name": "ECMWF IFS", "short": "欧洲中期天气预报中心",
 *             "resolutions": ["0p25", "0p1"] }]
 *
 * 2. GET /api/nwp/products?source=ecmwf
 *    成功 data: [{ "name": "温度与露点",
 *             "products": [{ "id": "t2m", "name": "2米温度", "family": "temperature",
 *                            "description": "温度填色 + 关键等温线", "minStep": 0 }] }]
 *    family ∈ temperature|wind|precip|snow|pressure|humidity|cape|anomaly|radar|phase|diagnostic|track
 *
 * 3. GET /api/nwp/areas
 *    成功 data: [{ "id": "china", "name": "中国" }]
 *
 * 4. GET /api/nwp/init-times?source=ecmwf&resolution=0p1
 *    成功 data: ["2026120418", "2026120412"]   // 降序，建议扫描 python/output 已有目录
 *
 * 5. GET /api/nwp/images?source=&resolution=&init=&area=&product=&steps=0,3,6
 *    成功 data: { "24": "/plot-output/ecmwf/20261204/18z/china/t2m/ifs_..._f024_t2m_china_0p1.png" }
 *    只返回已生成的图片，缺失时效不出现在返回对象中；不触发绘图。
 *
 * 6. POST /api/nwp/render   Content-Type: application/json
 *    请求 body: { "source": "ecmwf", "resolution": "0p1", "init": "2026120418",
 *            "area": "china", "product": "t2m", "steps": [24] }
 *    Java 调 Python：plot.py --request-file <tmp.json>
 *      请求 JSON: {"source":"ecmwf","product":"t2m","init":"2026120418",
 *                  "resol":"0p1","area":"china","steps":[24]}
 *      解析 stdout 末行 PLOT_RESULT=<json>，mode=series 时按 stepResults
 *      中 status=ok 的 step/png 收集；单时效可用 steps:[24] 走 single 模式。
 *    成功 data: { "images": { "24": "/plot-output/..." }, "failedSteps": [36] }
 *    部分时效失败不算接口失败（仍回 200）；全部失败才回 500。
 *    steps 数量建议 ≤ 57（0~168h 步长 3）；生成超时建议 120s/时效。
 * ========================================================================== */
