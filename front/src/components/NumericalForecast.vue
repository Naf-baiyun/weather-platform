<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import ForecastMap from './ForecastMap.vue'
import * as api from '../api/forecast'
import {
  areas as staticAreas,
  findProduct,
  initTimes as staticInitTimes,
  productGroups as staticProductGroups,
  sources as staticSources,
  steps,
} from '../data/forecast'

const selectedSource = ref('ecmwf')
const selectedProductId = ref('t2m')
const selectedAreaId = ref('china')
const selectedResolution = ref('0p1')
const selectedInit = ref('2026-12-04T18:00:00Z')
const currentStep = ref(24)
const isPlaying = ref(false)

// 接口数据（失败回退到 static 静态数据，保证无 Java 后端也能开发调试）
const sourceList = ref(staticSources)
const areaList = ref(staticAreas)
const initTimeList = ref(staticInitTimes)
const productGroupsBySource = ref({ ...staticProductGroups })

const DEMO_IMAGE_URL =
  '/plot-output/ecmwf/20261204/18z/china/t2m/ifs_20261204_18UTC_f024_t2m_china_0p1.png'

const imageMap = ref({})
const pendingRenderSteps = new Set()
const failedRenderSteps = new Set()

let playTimer = null

const sourceProducts = computed(() => productGroupsBySource.value[selectedSource.value] || [])
const currentSource = computed(() => sourceList.value.find((item) => item.id === selectedSource.value) || staticSources[0])
const currentArea = computed(() => areaList.value.find((item) => item.id === selectedAreaId.value) || staticAreas[0])
const currentProduct = computed(() => findProduct(selectedSource.value, selectedProductId.value))
const fillPercent = computed(() => `${(currentStep.value / 168) * 100}%`)
const currentImageUrl = computed(() => imageMap.value[currentStep.value] || DEMO_IMAGE_URL)

function apiParams(steps) {
  return {
    source: selectedSource.value,
    resolution: selectedResolution.value,
    init: api.initToApi(selectedInit.value),
    area: selectedAreaId.value,
    product: selectedProductId.value,
    steps,
  }
}

/** 拉取已生成图片清单（接口失败静默回退演示图）。 */
async function loadImages() {
  try {
    const map = await api.fetchImages(apiParams(steps))
    imageMap.value = map || {}
  } catch (error) {
    console.warn('[forecast] 图片清单接口不可用：', error)
    imageMap.value = {}
  }
}

/** 当前时效缺图时按需触发单时效出图（POST /render），失败不再重试。 */
async function ensureImage(step) {
  const key = String(step)
  if (imageMap.value[key] || pendingRenderSteps.has(key) || failedRenderSteps.has(key)) return
  pendingRenderSteps.add(key)
  try {
    const result = await api.renderProduct(apiParams([step]))
    const url = result?.images?.[key]
    if (url) imageMap.value = { ...imageMap.value, [key]: url }
    else failedRenderSteps.add(key)
  } catch (error) {
    failedRenderSteps.add(key)
    console.warn(`[forecast] f${step} 出图失败：`, error)
  } finally {
    pendingRenderSteps.delete(key)
  }
}

/** 加载下拉框元数据；接口不可用时保留当前（静态）数据。 */
async function loadMeta() {
  try {
    const [sourceData, productData, areaData, initData] = await Promise.all([
      api.fetchSources(),
      api.fetchProducts(selectedSource.value),
      api.fetchAreas(),
      api.fetchInitTimes(selectedSource.value, selectedResolution.value),
    ])
    if (Array.isArray(sourceData) && sourceData.length) sourceList.value = sourceData
    if (Array.isArray(productData) && productData.length) {
      productGroupsBySource.value = {
        ...productGroupsBySource.value,
        [selectedSource.value]: productData,
      }
    }
    if (Array.isArray(areaData) && areaData.length) areaList.value = areaData
    if (Array.isArray(initData) && initData.length) {
      initTimeList.value = initData
      if (!initData.some((item) => item.value === selectedInit.value)) {
        selectedInit.value = initData[0].value
      }
    }
  } catch (error) {
    console.warn('[forecast] 元数据接口不可用，使用本地静态数据：', error)
  }
}

function onSourceChange() {
  stopPlay()
  selectedResolution.value = currentSource.value.resolutions[0]
  selectedProductId.value = sourceProducts.value[0]?.products[0]?.id || 't2m'
  imageMap.value = {}
  failedRenderSteps.clear()
  loadMeta()
}

function stopPlay() {
  if (playTimer) {
    clearInterval(playTimer)
    playTimer = null
  }
  isPlaying.value = false
}

function advanceStep() {
  currentStep.value = currentStep.value >= 168 ? 0 : currentStep.value + 3
}

function togglePlay() {
  if (isPlaying.value) {
    stopPlay()
    return
  }
  isPlaying.value = true
  playTimer = setInterval(advanceStep, 700)
}

function stepBy(delta) {
  stopPlay()
  currentStep.value = Math.max(0, Math.min(168, currentStep.value + delta))
}

watch(
  currentStep,
  async (step) => {
    await nextTick()
    document.querySelector('.step-circle.active')?.scrollIntoView({ block: 'nearest' })
    ensureImage(step)
  },
  { immediate: true },
)

// 数据源/产品/区域/分辨率/起报时次任一变化：清空图片缓存并重新拉取已生成清单
watch(
  [selectedSource, selectedResolution, selectedProductId, selectedAreaId, selectedInit],
  () => {
    imageMap.value = {}
    loadImages()
  },
  { immediate: true },
)

onMounted(loadMeta)

onUnmounted(stopPlay)
</script>

<template>
  <div class="forecast-page">
    <header class="topbar">
      <div class="brand">
        <span class="brand-mark">W</span>
        <span class="brand-name">天气平台<small>WEATHER PLATFORM</small></span>
      </div>
      <nav class="nav">
        <span class="nav-item active">数值预报</span>
        <span class="nav-item muted">集合预报</span>
        <span class="nav-item muted">天气预警</span>
        <span class="nav-item muted">系统设置</span>
      </nav>
    </header>

    <div class="workspace">
      <aside class="panel left-panel">
        <div class="side-title"><span class="title-stripe"></span>产品选择区</div>

        <div class="field">
          <label for="source-select">数据源</label>
          <div class="select-wrap">
            <select id="source-select" v-model="selectedSource" @change="onSourceChange">
              <option v-for="source in sourceList" :key="source.id" :value="source.id">
                {{ source.name }} · {{ source.short }}
              </option>
            </select>
          </div>
        </div>

        <div class="field">
          <label for="product-select">产品</label>
          <div class="select-wrap">
            <select id="product-select" v-model="selectedProductId">
              <optgroup v-for="group in sourceProducts" :key="group.name" :label="group.name">
                <option v-for="product in group.products" :key="product.id" :value="product.id">
                  {{ product.name }}
                </option>
              </optgroup>
            </select>
          </div>
        </div>

        <div class="product-card">
          <div class="product-id">{{ currentProduct.id }}</div>
          <div class="product-desc">{{ currentProduct.description }}</div>
        </div>

        <div class="field">
          <label for="area-select">预报区域</label>
          <div class="select-wrap">
            <select id="area-select" v-model="selectedAreaId">
              <option v-for="area in areaList" :key="area.id" :value="area.id">{{ area.name }}</option>
            </select>
          </div>
        </div>

        <div class="field-row">
          <div class="field">
            <label for="resolution-select">分辨率</label>
            <div class="select-wrap">
              <select id="resolution-select" v-model="selectedResolution">
                <option v-for="res in currentSource.resolutions" :key="res" :value="res">{{ res }}</option>
              </select>
            </div>
          </div>
          <div class="field">
            <label for="init-select">起报时次</label>
            <div class="select-wrap">
            <select id="init-select" v-model="selectedInit">
              <option v-for="init in initTimeList" :key="init.value" :value="init.value">{{ init.label }}</option>
            </select>
            </div>
          </div>
        </div>

      </aside>

      <main class="panel center-panel">
        <div class="timeline">
          <button class="play-button" type="button" :aria-label="isPlaying ? '暂停播放' : '播放时效动画'" @click="togglePlay">
            <span :class="isPlaying ? 'icon-pause' : 'icon-play'"></span>
          </button>
          <input
            v-model.number="currentStep"
            class="range"
            type="range"
            min="0"
            max="168"
            step="3"
            :style="{ '--fill': fillPercent }"
            aria-label="预报时效"
          />
        </div>

        <div class="map-shell">
          <ForecastMap
            :source="selectedSource"
            :product="currentProduct"
            :area="currentArea"
            :step="currentStep"
            :resolution="selectedResolution"
            :image-url="currentImageUrl"
          />
        </div>

      </main>

      <aside class="panel right-panel">
        <div class="step-list">
          <div v-for="step in steps" :key="step" class="step-item">
            <button
              type="button"
              class="step-circle"
              :class="{ active: step === currentStep }"
              @click="stepBy(step - currentStep)"
            >{{ step }}</button>
          </div>
        </div>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.forecast-page {
  height: 100vh;
  min-height: 640px;
  display: flex;
  flex-direction: column;
  background: #eef3f7;
  overflow: hidden;
}

.topbar {
  height: 48px;
  flex: none;
  display: flex;
  align-items: center;
  padding: 0 22px;
  background: linear-gradient(90deg, #123d61 0%, #1f5f8d 62%, #287ead 100%);
  color: #fff;
  box-shadow: 0 2px 10px rgba(18, 61, 97, 0.22);
  z-index: 2;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 226px;
}

.brand-mark {
  width: 26px;
  height: 26px;
  border-radius: 6px;
  display: grid;
  place-items: center;
  background: rgba(255, 255, 255, 0.16);
  border: 1px solid rgba(255, 255, 255, 0.35);
  font-weight: 800;
  font-size: 17px;
}

.brand-name {
  display: flex;
  flex-direction: column;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 1px;
  line-height: 1.2;
}

.brand-name small {
  font-size: 8px;
  letter-spacing: 1.4px;
  opacity: 0.68;
  margin-top: 2px;
}

.nav {
  display: flex;
  height: 100%;
  gap: 4px;
}

.nav-item {
  display: flex;
  align-items: center;
  padding: 0 18px;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.72);
  border-bottom: 3px solid transparent;
}

.nav-item.active {
  color: #fff;
  font-weight: 700;
  border-bottom-color: #7dd3fc;
  background: rgba(255, 255, 255, 0.08);
}

.nav-item.muted {
  cursor: default;
}

.workspace {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: clamp(240px, 20vw, 320px) minmax(0, 1fr) clamp(264px, 21.5vw, 344px);
  gap: 0;
  padding: 0;
}

.panel {
  background: #fff;
  border: 1px solid #dce6ee;
  border-radius: 0;
  box-shadow: none;
}

.left-panel {
  padding: 14px 12px;
  overflow-y: auto;
}

.side-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 700;
  color: #173a58;
  margin-bottom: 18px;
}

.title-stripe {
  width: 4px;
  height: 16px;
  border-radius: 2px;
  background: #2f83bd;
}

.field {
  min-width: 0;
  margin-bottom: 16px;
}

.field label {
  display: block;
  font-size: 13px;
  color: #52697d;
  margin-bottom: 7px;
}

.field-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.select-wrap {
  position: relative;
}

.select-wrap::after {
  content: '';
  position: absolute;
  right: 11px;
  top: 50%;
  width: 6px;
  height: 6px;
  border-right: 1.5px solid #7890a3;
  border-bottom: 1.5px solid #7890a3;
  transform: translateY(-70%) rotate(45deg);
  pointer-events: none;
}

select {
  width: 100%;
  height: 38px;
  padding: 0 28px 0 12px;
  appearance: none;
  border: 1px solid #cfdce7;
  border-radius: 6px;
  background: #f8fbfd;
  color: #1f3a50;
  font-size: 13px;
  outline: none;
  cursor: pointer;
}

select:focus {
  border-color: #3d8fc4;
  box-shadow: 0 0 0 3px rgba(61, 143, 196, 0.12);
}

.product-card {
  padding: 12px 14px;
  margin-bottom: 16px;
  border-radius: 7px;
  background: #f1f7fb;
  border: 1px solid #dceaf4;
}

.product-id {
  font-family: Consolas, Monaco, monospace;
  font-size: 13px;
  color: #1f6d9e;
  font-weight: 700;
}

.product-desc {
  margin-top: 6px;
  font-size: 12px;
  color: #6b8091;
  line-height: 1.55;
}

.center-panel {
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.timeline {
  height: 56px;
  flex: none;
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 0 20px;
  border: none;
  background: var(--map-bg);
}

.play-button {
  width: 40px;
  height: 40px;
  flex: none;
  border: none;
  border-radius: 50%;
  background: #1f6d9e;
  display: grid;
  place-items: center;
  cursor: pointer;
  box-shadow: 0 3px 8px rgba(31, 109, 158, 0.24);
}

.play-button:hover {
  background: #17587f;
}

.icon-play {
  width: 0;
  height: 0;
  margin-left: 3px;
  border-top: 6px solid transparent;
  border-bottom: 6px solid transparent;
  border-left: 10px solid #fff;
}

.icon-pause {
  width: 10px;
  height: 12px;
  border-left: 3px solid #fff;
  border-right: 3px solid #fff;
}

.range {
  flex: 1;
  min-width: 80px;
  height: 8px;
  appearance: none;
  border-radius: 4px;
  outline: none;
  cursor: pointer;
  background: linear-gradient(90deg, #2f83bd var(--fill), #dce6ee var(--fill));
}

.range::-webkit-slider-thumb {
  appearance: none;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #fff;
  border: 3px solid #1f6d9e;
  box-shadow: 0 1px 5px rgba(31, 109, 158, 0.35);
}

.range::-moz-range-thumb {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: #fff;
  border: 3px solid #1f6d9e;
}

.map-shell {
  flex: 1;
  min-height: 0;
  width: calc(100% - 128px);
  max-width: 1040px;
  margin: 0 auto;
  border-radius: 0;
  border: none;
  overflow: hidden;
}

.right-panel {
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
}

.step-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scrollbar-width: none;
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  align-content: start;
  justify-items: center;
  gap: 12px 0;
  padding: 14px 0 10px;
}

.step-list::-webkit-scrollbar {
  display: none;
}

.step-item {
  min-height: 0;
  display: grid;
  place-items: center;
}

.step-circle {
  width: 38px;
  height: 38px;
  display: grid;
  place-items: center;
  padding: 0;
  border-radius: 50%;
  border: 1px solid #c6d9e6;
  background: #f8fbfd;
  color: #496579;
  font-family: inherit;
  font-size: 13px;
  font-weight: 700;
  line-height: 1;
  cursor: pointer;
  transition: background 0.18s ease, border-color 0.18s ease, color 0.18s ease;
}

.step-circle:hover {
  background: linear-gradient(135deg, #e8f4fc, #bcdcf1);
  border-color: #7db4d8;
  color: #17587f;
}

.step-circle.active,
.step-circle.active:hover {
  background: #1f6d9e;
  border-color: #1f6d9e;
  color: #fff;
  box-shadow: 0 0 0 2px rgba(31, 109, 158, 0.14);
}

@media (max-width: 1180px) {
  .step-circle {
    width: 32px;
    height: 32px;
    font-size: 12px;
  }
  select {
    height: 34px;
    font-size: 12px;
  }
  .brand {
    min-width: 190px;
  }
  .nav-item {
    padding: 0 12px;
  }
}

@media (max-width: 900px) {
  .forecast-page {
    height: auto;
    min-height: 100vh;
    overflow: visible;
  }
  .topbar {
    flex-wrap: wrap;
    height: auto;
    min-height: 40px;
    padding: 10px 14px;
    gap: 8px;
  }
  .nav {
    order: 3;
    width: 100%;
  }
  .workspace {
    grid-template-columns: 1fr;
  }
  .left-panel,
  .right-panel {
    max-height: none;
  }
  .center-panel {
    min-height: 620px;
  }
  .step-list {
    max-height: 260px;
  }
}
</style>
