<script setup>
import { computed } from 'vue'
import { palettes, sources } from '../data/forecast'

const props = defineProps({
  source: { type: String, required: true },
  product: { type: Object, required: true },
  area: { type: Object, required: true },
  step: { type: Number, required: true },
  resolution: { type: String, required: true },
  imageUrl: { type: String, default: '' },
})

const chinaPath =
  'M166 214 L215 184 L273 168 L326 137 L392 146 L448 112 L512 132 L568 104 L632 138 L696 121 L754 164 L812 188 L832 240 L792 284 L808 340 L772 392 L720 418 L682 468 L620 502 L566 480 L520 516 L470 488 L422 520 L370 486 L320 470 L270 426 L230 380 L190 340 L158 284 Z'
const hainanPath = 'M552 520 C568 510 590 516 596 532 C586 548 562 552 548 540 Z'
const taiwanPath = 'M772 392 C786 400 794 424 786 448 C772 442 764 414 772 392 Z'

const gridLines = [
  { x1: 100, y1: 120, x2: 900, y2: 120, label: '50°N' },
  { x1: 90, y1: 230, x2: 910, y2: 230, label: '40°N' },
  { x1: 80, y1: 340, x2: 920, y2: 340, label: '30°N' },
  { x1: 70, y1: 450, x2: 930, y2: 450, label: '20°N' },
  { x1: 260, y1: 70, x2: 260, y2: 560, label: '90°E' },
  { x1: 420, y1: 70, x2: 420, y2: 560, label: '105°E' },
  { x1: 580, y1: 70, x2: 580, y2: 560, label: '120°E' },
  { x1: 740, y1: 70, x2: 740, y2: 560, label: '135°E' },
]

const cities = [
  { name: '北京', x: 620, y: 205 },
  { name: '上海', x: 720, y: 330 },
  { name: '广州', x: 590, y: 465 },
  { name: '深圳', x: 602, y: 482 },
  { name: '成都', x: 435, y: 360 },
  { name: '武汉', x: 565, y: 365 },
  { name: '西安', x: 505, y: 300 },
  { name: '沈阳', x: 690, y: 200 },
]

const blobSeeds = [
  { x: 300, y: 230, r: 130, c: 8, phase: 0.4 },
  { x: 430, y: 190, r: 110, c: 2, phase: 1.6 },
  { x: 540, y: 275, r: 145, c: 6, phase: 2.3 },
  { x: 650, y: 215, r: 120, c: 1, phase: 3.1 },
  { x: 710, y: 350, r: 135, c: 7, phase: 0.9 },
  { x: 580, y: 420, r: 125, c: 3, phase: 2.7 },
  { x: 445, y: 420, r: 110, c: 5, phase: 1.2 },
  { x: 360, y: 335, r: 100, c: 4, phase: 4.0 },
  { x: 760, y: 445, r: 95, c: 6, phase: 2.0 },
  { x: 510, y: 145, r: 90, c: 0, phase: 3.7 },
]

const barbSeeds = [
  [320, 245, 24], [380, 210, 36], [445, 280, 18], [500, 240, 42], [560, 300, 30],
  [620, 250, 12], [680, 290, 48], [740, 330, 22], [390, 370, 28], [455, 410, 40],
  [520, 380, 16], [585, 440, 34], [650, 400, 26], [710, 460, 44], [340, 330, 20],
  [485, 165, 38], [600, 180, 14], [750, 390, 32], [560, 490, 24], [680, 220, 46],
]

const palette = computed(() => palettes[props.product.family] || palettes.temperature)
const sourceName = computed(() => sources.find((s) => s.id === props.source)?.name || props.source)

const blobs = computed(() => {
  const phase = props.step / 3
  return blobSeeds.map((b) => ({
    cx: b.x + Math.sin(phase * 0.32 + b.phase) * 34,
    cy: b.y + Math.cos(phase * 0.24 + b.phase) * 20,
    rx: b.r * (1 + Math.sin(phase * 0.18 + b.phase) * 0.08),
    ry: b.r * 0.78,
    fill: palette.value.colors[b.c % palette.value.colors.length],
  }))
})

const barbs = computed(() => {
  const phase = props.step / 3
  return barbSeeds.map(([x, y, angle], i) => ({
    x,
    y,
    angle: angle + Math.sin(phase * 0.22 + i) * 12,
    length: 20 + ((i % 4) * 3),
  }))
})

const legendX = 742
const legendY = 522
const legendW = 198
const legendH = 12

const ticks = computed(() => palette.value.ticks || [])
const tickX = (index) => {
  if (ticks.value.length <= 1) return legendX + legendW / 2
  return legendX + (index / (ticks.value.length - 1)) * legendW
}

const titleText = computed(() => `${sourceName.value}  ${props.resolution}  ${props.product.name}`)

</script>

<template>
  <div class="map-preview">
    <img v-if="imageUrl" :src="imageUrl" class="case-image" alt="数值预报案例图" />
    <svg
      v-else
      viewBox="0 0 1000 640"
      preserveAspectRatio="xMidYMid meet"
      role="img"
      :aria-label="`${titleText} 预报示意图`"
    >
      <defs>
        <linearGradient id="seaGradient" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#eaf4fb" />
          <stop offset="100%" stop-color="#dbeaf4" />
        </linearGradient>
        <filter id="softBlur" x="-40%" y="-40%" width="180%" height="180%">
          <feGaussianBlur stdDeviation="24" />
        </filter>
        <clipPath id="landClip">
          <path :d="chinaPath" />
          <path :d="hainanPath" />
          <path :d="taiwanPath" />
        </clipPath>
        <marker id="arrowHead" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
          <path d="M 0 0 L 10 5 L 0 10 z" fill="#596b7a" />
        </marker>
      </defs>

      <rect x="0" y="0" width="1000" height="640" fill="url(#seaGradient)" />

      <g class="grid">
        <line v-for="line in gridLines" :key="`l-${line.label}`" :x1="line.x1" :y1="line.y1" :x2="line.x2" :y2="line.y2" />
        <text v-for="line in gridLines.filter((_, i) => i < 4)" :key="`t-${line.label}`" :x="line.x2 - 6" :y="line.y1 - 6" text-anchor="end">{{ line.label }}</text>
        <text v-for="line in gridLines.filter((_, i) => i >= 4)" :key="`b-${line.label}`" :x="line.x1 + 6" :y="line.y2 - 8">{{ line.label }}</text>
      </g>

      <g :transform="area.transform">
        <path :d="chinaPath" fill="#f4f6ee" stroke="#93a797" stroke-width="1.6" />
        <path :d="hainanPath" fill="#f4f6ee" stroke="#93a797" stroke-width="1.2" />
        <path :d="taiwanPath" fill="#f4f6ee" stroke="#93a797" stroke-width="1.2" />

        <g clip-path="url(#landClip)">
          <ellipse
            v-for="(blob, i) in blobs"
            :key="`blob-${i}`"
            :cx="blob.cx"
            :cy="blob.cy"
            :rx="blob.rx"
            :ry="blob.ry"
            :fill="blob.fill"
            opacity="0.76"
            filter="url(#softBlur)"
          />
        </g>

        <path :d="chinaPath" fill="none" stroke="#667b6b" stroke-width="1.2" opacity="0.9" />
        <path :d="hainanPath" fill="none" stroke="#667b6b" stroke-width="1" opacity="0.9" />
        <path :d="taiwanPath" fill="none" stroke="#667b6b" stroke-width="1" opacity="0.9" />

        <g v-if="product.family === 'wind' || product.family === 'humidity'" class="barbs">
          <g v-for="(b, i) in barbs" :key="`barb-${i}`" :transform="`translate(${b.x} ${b.y}) rotate(${b.angle})`">
            <line x1="0" y1="0" :x2="b.length" y2="0" marker-end="url(#arrowHead)" />
            <line x1="6" y1="-4" x2="6" y2="4" />
            <line x1="12" y1="-4" x2="12" y2="4" />
          </g>
        </g>

        <g class="cities">
          <g v-for="city in cities" :key="city.name">
            <circle :cx="city.x" :cy="city.y" r="2.6" />
            <text :x="city.x + 6" :y="city.y + 4">{{ city.name }}</text>
          </g>
        </g>
      </g>

      <g class="legend">
        <text :x="legendX" :y="legendY - 8" class="legend-unit">{{ product.family === 'phase' ? '降水相态' : `色标 / ${palette.unit || product.name}` }}</text>
        <rect
          v-for="(color, i) in palette.colors"
          :key="`legend-${i}`"
          :x="legendX + (i * legendW) / palette.colors.length"
          :y="legendY"
          :width="legendW / palette.colors.length + 0.6"
          :height="legendH"
          :fill="color"
        />
        <rect :x="legendX" :y="legendY" :width="legendW" :height="legendH" class="legend-border" />
        <text
          v-for="(tick, i) in ticks"
          :key="`tick-${i}`"
          :x="tickX(i)"
          :y="legendY + 27"
          text-anchor="middle"
          class="legend-tick"
        >{{ tick }}</text>
      </g>

      <text x="742" y="596" class="preview-note">前端演示图 · 接入后端后替换为 Python 绘图结果</text>
    </svg>
  </div>
</template>

<style scoped>
.map-preview {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--map-bg);
}

.case-image {
  display: block;
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
}

svg {
  display: block;
  width: 100%;
  height: 100%;
}

.grid line {
  stroke: #a8bfcc;
  stroke-width: 0.8;
  stroke-dasharray: 4 5;
  opacity: 0.7;
}

.grid text {
  fill: #7792a3;
  font-size: 11px;
}

.barbs line {
  stroke: #4d5f6d;
  stroke-width: 1.5;
  stroke-linecap: round;
}

.cities circle {
  fill: #263846;
  stroke: #fff;
  stroke-width: 1;
}

.cities text {
  fill: #263846;
  font-size: 11px;
  font-weight: 600;
  paint-order: stroke;
  stroke: #fff;
  stroke-width: 2.6px;
  stroke-linejoin: round;
}

.legend-unit {
  fill: #334e63;
  font-size: 11px;
  font-weight: 700;
}

.legend-border {
  fill: none;
  stroke: #4f6576;
  stroke-width: 1;
}

.legend-tick {
  fill: #40586a;
  font-size: 10px;
}

.preview-note {
  fill: #6b8496;
  font-size: 10px;
}
</style>
