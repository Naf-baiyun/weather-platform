<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import * as api from '../api/forecast'

const emit = defineEmits(['close'])

const source = ref('ecmwf')
const productId = ref('')
const loading = ref(false)
const saving = ref(false)
const message = ref('')

// 预览相关
const previewing = ref(false)
const previewUrl = ref('')
const previewArea = ref('china')
const previewInit = ref('')
const previewResol = ref('0p1')
const previewStep = ref(24)
const areaOptions = ref([{ id: 'china', name: '中国' }])
const initOptions = ref([])

const settings = ref({ layers: {}, products: {}, palettes: {} })
// 草稿：颜色改动统一走 edits，保存时一次提交
const paletteDraft = ref({})       // { name: [colors] }
const layerDraft = ref({})         // { "productId|layerName|field": value }
const behaviorDraft = ref({})      // { productId: { showValues, values:{...} } }

const products = computed(() => settings.value.products || {})
const layers = computed(() => settings.value.layers || {})
const currentProduct = computed(() => products.value[productId.value] || null)

/** 当前产品引用的填色图层 → 去重后的调色盘家族（预览右栏竖排展示）。 */
const productPalettes = computed(() => {
  const p = currentProduct.value
  if (!p) return []
  const seen = new Set()
  const out = []
  for (const layerName of p.layers || []) {
    const meta = layers.value[layerName]
    const family = meta?.palette
    if (!family || seen.has(family)) continue
    seen.add(family)
    out.push({ family, label: meta.label || layerName })
  }
  return out
})

const productList = computed(() =>
  Object.entries(products.value).map(([id, p]) => ({ id, title: p.title || id })))

/** 产品带样式的图层列表（迁移后线色都在 styles 里）。 */
const styledLayers = computed(() => {
  const p = currentProduct.value
  if (!p) return []
  return Object.entries(p.styles || {}).map(([name, fields]) => ({
    name,
    fields,
    meta: layers.value[name] || { label: name, colorFields: ['colors'] },
  }))
})

/** 色板的当前草稿颜色（优先草稿）。 */
function paletteColors(name) {
  return paletteDraft.value[name] || settings.value.palettes?.[name] || []
}

/** 图层字段当前值（草稿 > 产品 styles > 图层默认）。 */
function fieldValue(layerName, field, fallback) {
  const p = currentProduct.value
  const key = `${productId.value}|${layerName}|${field}`
  if (key in layerDraft.value) return layerDraft.value[key]
  return p?.styles?.[layerName]?.[field] ?? fallback ?? ''
}

function setPaletteColor(name, index, value) {
  const colors = [...paletteColors(name)]
  colors[index] = value
  paletteDraft.value = { ...paletteDraft.value, [name]: colors }
}

function setLayerField(layerName, field, value) {
  const key = `${productId.value}|${layerName}|${field}`
  layerDraft.value = { ...layerDraft.value, [key]: value }
}

function behavior(productIdValue, field) {
  const p = products.value[productIdValue]
  const draft = behaviorDraft.value[productIdValue] || {}
  if (field === 'showValues') {
    return field in draft ? draft.showValues : !!(p?.showValues)
  }
  return draft.values || p?.values || {}
}

function setBehavior(field, value) {
  const p = behavior(productId.value, field === 'showValues' ? 'showValues' : 'values')
  const next = { ...(behaviorDraft.value[productId.value] || {}) }
  if (field === 'showValues') {
    next.showValues = value
  } else {
    next.values = { ...p, ...value }
  }
  behaviorDraft.value = { ...behaviorDraft.value, [productId.value]: next }
}

async function load() {
  loading.value = true
  message.value = ''
  try {
    const data = await api.fetchColorSettings(source.value)
    settings.value = {
      layers: data?.layers || {},
      products: data?.products || {},
      palettes: data?.palettes || {},
    }
    paletteDraft.value = {}
    layerDraft.value = {}
    behaviorDraft.value = {}
    const ids = Object.keys(products.value)
    if (!ids.includes(productId.value)) productId.value = ids[0] || ''
  } catch (error) {
    message.value = `加载失败：${error.message}`
  } finally {
    loading.value = false
  }
}

function resetDraft() {
  paletteDraft.value = {}
  layerDraft.value = {}
  behaviorDraft.value = {}
  message.value = '已放弃未保存的修改'
}

/** 收集所有草稿为 patch.edits。 */
function collectEdits() {
  const edits = []
  for (const [name, colors] of Object.entries(paletteDraft.value)) {
    edits.push({ scope: 'palette', name, colors })
  }
  for (const [key, value] of Object.entries(layerDraft.value)) {
    const [pid, layerName, field] = key.split('|')
    edits.push({
      scope: 'layer',
      source: source.value,
      product: pid,
      layer: layerName,
      fields: { [field]: value },
    })
  }
  for (const [pid, draft] of Object.entries(behaviorDraft.value)) {
    if ('showValues' in draft) {
      edits.push({ scope: 'behavior', source: source.value, product: pid,
        field: 'showValues', value: !!draft.showValues })
    }
    if (draft.values && Object.keys(draft.values).length) {
      edits.push({ scope: 'behavior', source: source.value, product: pid,
        field: 'values', value: draft.values })
    }
  }
  return edits
}

async function save() {
  const edits = collectEdits()
  if (!edits.length) {
    message.value = '没有待保存的修改'
    return
  }
  saving.value = true
  message.value = ''
  try {
    await api.saveColorSettings({ edits })
    message.value = `已保存 ${edits.length} 项修改，下次绘图生效`
    await load()
  } catch (error) {
    message.value = `保存失败：${error.message}`
  } finally {
    saving.value = false
  }
}

/** 把草稿颜色组装成 Python customConfig（palettes + layers），仅用于临时预览。 */
function buildCustomConfig() {
  const style = {}
  if (Object.keys(paletteDraft.value).length) {
    style.palettes = { ...paletteDraft.value }
  }
  const layers = {}
  const prefix = `${productId.value}|`
  for (const [key, value] of Object.entries(layerDraft.value)) {
    if (!key.startsWith(prefix)) continue
    const [, layerName, field] = key.split('|')
    ;(layers[layerName] ||= {})[field] = value
  }
  if (Object.keys(layers).length) style.layers = layers
  return Object.keys(style).length ? { style } : {}
}

/** 用草稿配色临时出一张图预览（不落盘配置）。 */
async function preview() {
  if (!productId.value) {
    message.value = '请先选择一个产品'
    return
  }
  previewing.value = true
  message.value = ''
  try {
    const init = previewInit.value
      ? api.initToApi(previewInit.value)
      : (initOptions.value[0]?.value
          ? api.initToApi(initOptions.value[0].value)
          : undefined)
    const result = await api.previewColor({
      source: source.value,
      resolution: previewResol.value,
      init,
      area: previewArea.value,
      product: productId.value,
      step: previewStep.value,
      customConfig: buildCustomConfig(),
    })
    previewUrl.value = `${result.image}?t=${Date.now()}`
    message.value = '预览已更新（临时效果，未保存）'
  } catch (error) {
    message.value = `预览失败：${error.message}`
  } finally {
    previewing.value = false
  }
}

/** 加载预览用的区域与起报时次下拉。 */
async function loadPreviewMeta() {
  try {
    const [areas, inits] = await Promise.all([
      api.fetchAreas(),
      api.fetchInitTimes(source.value, previewResol.value),
    ])
    if (Array.isArray(areas) && areas.length) {
      areaOptions.value = areas
      if (!areas.some((a) => a.id === previewArea.value)) previewArea.value = areas[0].id
    }
    if (Array.isArray(inits) && inits.length) {
      initOptions.value = inits
      previewInit.value = inits[0].value
    }
  } catch (error) {
    console.warn('[settings] 预览元数据加载失败：', error)
  }
}

watch(source, () => { load(); loadPreviewMeta() })
watch(previewResol, loadPreviewMeta)
onMounted(() => { load(); loadPreviewMeta() })
</script>

<template>
  <div class="settings-panel">
    <div class="settings-head">
      <h2>系统设置 · 配色</h2>
      <button class="btn-close" type="button" @click="emit('close')">返回预报页</button>
    </div>

    <div class="toolbar">
      <label>数据源
        <select v-model="source">
          <option value="ecmwf">ECMWF</option>
          <option value="gfs">GFS</option>
        </select>
      </label>
      <button class="btn" type="button" :disabled="loading" @click="load">刷新</button>
      <button class="btn" type="button" :disabled="saving" @click="save">保存</button>
      <button class="btn ghost" type="button" @click="resetDraft">放弃修改</button>
      <span class="message" :class="{ error: message.startsWith('保存失败') || message.startsWith('加载失败') }">{{ message }}</span>
    </div>

    <div v-if="loading" class="hint">加载中…</div>

    <div v-else class="settings-body">
      <!-- 预览条：左产品选择，中展示图，右调色板（竖排色块） -->
      <div class="preview-bar">
        <div class="preview-controls">
          <label>产品
            <select v-model="productId">
              <option v-for="item in productList" :key="item.id" :value="item.id">{{ item.title }}（{{ item.id }}）</option>
            </select>
          </label>
          <label>预览区域
            <select v-model="previewArea">
              <option v-for="a in areaOptions" :key="a.id" :value="a.id">{{ a.name }}</option>
            </select>
          </label>
          <label>起报时次
            <select v-model="previewInit">
              <option v-for="t in initOptions" :key="t.value" :value="t.value">{{ t.label }}</option>
            </select>
          </label>
          <label>分辨率
            <select v-model="previewResol">
              <option value="0p25">0p25</option>
              <option value="0p1">0p1</option>
            </select>
          </label>
          <label>时效
            <input v-model.number="previewStep" type="number" min="0" step="3" class="step-input" />
          </label>
          <button class="btn" type="button" :disabled="previewing || !productId" @click="preview">
            {{ previewing ? '出图中…' : '预览效果' }}
          </button>
        </div>
        <div class="preview-image">
          <img v-if="previewUrl" :src="previewUrl" alt="配色预览图" />
          <span v-else class="preview-placeholder">改色后点“预览效果”查看临时出图</span>
        </div>
        <div class="palette-side">
          <div v-if="!productPalettes.length" class="palette-empty">该产品没有可编辑的填色色板</div>
          <div v-for="g in productPalettes" :key="g.family" class="palette-group">
            <div class="palette-group-title">{{ g.label }} <span class="family">{{ g.family }}</span></div>
            <div class="vswatches">
              <label v-for="(color, index) in paletteColors(g.family)" :key="index" class="vswatch" :title="color">
                <input type="color" :value="color" @input="setPaletteColor(g.family, index, $event.target.value)" />
              </label>
            </div>
          </div>
        </div>
      </div>

      <!-- 产品配置：线色与数值标注 -->
      <section class="section">
        <div v-if="currentProduct" class="product-detail">
          <h3>{{ currentProduct.title }} · 线色</h3>
          <p class="hint">只列出该产品配方引用的线类图层；levels 为只读刻度，不在此处修改。</p>
          <div v-for="item in styledLayers" :key="item.name" class="layer-row">
            <div class="layer-name">{{ item.meta.label || item.name }}</div>
            <div class="layer-fields">
              <template v-for="field in (item.meta.colorFields || ['colors'])" :key="field">
                <label v-if="field === 'colors' && typeof fieldValue(item.name, field) === 'string'" class="field-inline">
                  <span>颜色</span>
                  <input type="color" :value="fieldValue(item.name, field, item.meta.colors)" @input="setLayerField(item.name, field, $event.target.value)" />
                </label>
                <label v-else-if="field === 'colors'" class="field-inline">
                  <span>分段颜色（{{ fieldValue(item.name, field).length }} 段）</span>
                  <span class="array-hint">暂不支持逐段编辑</span>
                </label>
                <label v-else class="field-inline">
                  <span>{{ field === 'extrema_high_color' ? 'H 颜色' : 'L 颜色' }}</span>
                  <input type="color" :value="fieldValue(item.name, field, field === 'extrema_high_color' ? item.meta.extremaHighColor : item.meta.extremaLowColor)" @input="setLayerField(item.name, field, $event.target.value)" />
                </label>
              </template>
            </div>
          </div>

          <h3>填色数值标注</h3>
          <div class="behavior-row">
            <label class="field-inline">
              <span>显示逐行数值（showValues）</span>
              <input type="checkbox" :checked="behavior(productId, 'showValues')" @change="setBehavior('showValues', $event.target.checked)" />
            </label>
          </div>
          <div class="behavior-row values">
            <label class="field-inline"><span>数值颜色</span>
              <input type="color" :value="behavior(productId, 'values').color || '#666666'" @input="setBehavior('values', { color: $event.target.value })" />
            </label>
            <label class="field-inline"><span>格式</span>
              <input type="text" :value="behavior(productId, 'values').fmt || '%.0f'" @input="setBehavior('values', { fmt: $event.target.value })" />
            </label>
            <label class="field-inline"><span>抽稀步长</span>
              <input type="number" min="0" :value="behavior(productId, 'values').stride ?? 0" @input="setBehavior('values', { stride: Number($event.target.value) })" />
            </label>
            <label class="field-inline"><span>字号</span>
              <input type="number" min="1" step="0.5" :value="behavior(productId, 'values').fontsize ?? 5.5" @input="setBehavior('values', { fontsize: Number($event.target.value) })" />
            </label>
          </div>
        </div>
        <div v-else class="hint">该产品数据源下暂无产品配置。</div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.settings-panel { height: 100vh; display: flex; flex-direction: column; background: #eef3f7; overflow: hidden; }
.settings-head { height: 48px; flex: none; display: flex; align-items: center; justify-content: space-between; padding: 0 22px; background: linear-gradient(90deg,#123d61,#287ead); color: #fff; }
.settings-head h2 { font-size: 16px; margin: 0; }
.btn-close { background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.35); color: #fff; border-radius: 6px; padding: 5px 12px; cursor: pointer; }
.toolbar { display: flex; align-items: center; gap: 10px; padding: 10px 22px; background: #fff; border-bottom: 1px solid #d8e2ea; }
.toolbar label { font-size: 13px; color: #36506b; display: flex; align-items: center; gap: 5px; }
.toolbar select { border: 1px solid #c6d4e0; border-radius: 4px; padding: 4px 8px; background: #fff; }
.btn { border: 1px solid #2b7bb9; background: #2b7bb9; color: #fff; border-radius: 5px; padding: 5px 14px; cursor: pointer; }
.btn:disabled { opacity: .5; cursor: not-allowed; }
.btn.ghost { background: #fff; color: #36506b; border-color: #c6d4e0; }
.message { font-size: 13px; color: #2c7a4b; }
.message.error { color: #c0392b; }
.hint { color: #6b8299; font-size: 13px; padding: 10px 22px; }
.settings-body { flex: 1; overflow: auto; padding: 0 22px 24px; }
.preview-bar { display: flex; gap: 16px; margin: 14px 0; padding: 12px; background: #f4f9fd; border: 1px solid #d8e2ea; border-radius: 8px; }
.preview-controls { flex: 0 0 auto; display: flex; flex-direction: column; gap: 8px; }
.preview-controls label { font-size: 12px; color: #36506b; display: flex; align-items: center; gap: 6px; }
.preview-controls select { width: 200px; border: 1px solid #c6d4e0; border-radius: 4px; padding: 3px 6px; background: #fff; }
.step-input { width: 70px; border: 1px solid #c6d4e0; border-radius: 4px; padding: 3px 6px; }
.preview-image { flex: 1; min-width: 0; height: 380px; display: flex; align-items: center; justify-content: center; background: #fff; border: 1px solid #e2eaf1; border-radius: 6px; overflow: hidden; }
.preview-image img { max-width: 100%; max-height: 100%; object-fit: contain; }
.preview-placeholder { color: #8aa0b4; font-size: 13px; }
.palette-side { flex: 0 0 180px; max-height: 380px; overflow: auto; background: #fff; border: 1px solid #e2eaf1; border-radius: 6px; padding: 10px; display: flex; flex-direction: column; gap: 12px; }
.palette-empty { color: #8aa0b4; font-size: 12px; }
.palette-group-title { font-size: 12px; color: #24405c; font-weight: 600; }
.family { color: #8aa0b4; font-weight: 400; margin-left: 4px; }
.vswatches { display: flex; flex-direction: column; gap: 0; margin-top: 6px; width: 90px; }
.vswatch { display: block; }
.vswatch input { display: block; width: 100%; height: 22px; padding: 0; border: none; border-bottom: 1px solid #fff; border-radius: 0; cursor: pointer; background: none; }
.vswatch:last-child input { border-bottom: none; }
.section { background: #fff; border: 1px solid #d8e2ea; border-radius: 8px; padding: 16px; }
.product-detail h3 { font-size: 14px; color: #24405c; margin: 16px 0 8px; }
.layer-row { display: flex; align-items: center; gap: 16px; border-top: 1px solid #eef2f6; padding: 8px 0; }
.layer-name { width: 240px; font-size: 13px; color: #36506b; }
.layer-fields { display: flex; flex-wrap: wrap; gap: 16px; }
.field-inline { display: flex; align-items: center; gap: 6px; font-size: 13px; color: #36506b; }
.field-inline input[type="color"] { width: 30px; height: 24px; padding: 0; border: 1px solid #c6d4e0; cursor: pointer; }
.field-inline input[type="text"] { width: 80px; border: 1px solid #c6d4e0; border-radius: 4px; padding: 3px 6px; }
.field-inline input[type="number"] { width: 70px; border: 1px solid #c6d4e0; border-radius: 4px; padding: 3px 6px; }
.array-hint { color: #9aabbc; }
.behavior-row { padding: 6px 0; }
.behavior-row.values { display: flex; flex-wrap: wrap; gap: 16px; }
</style>
