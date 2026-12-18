<script setup>
defineProps({
  source: { type: String, required: true },
  product: { type: Object, required: true },
  area: { type: Object, required: true },
  step: { type: Number, required: true },
  resolution: { type: String, required: true },
  imageUrl: { type: String, default: '' },
})
</script>

<template>
  <div class="map-preview">
    <img v-if="imageUrl" :src="imageUrl" class="case-image" alt="数值预报案例图" />
    <div v-else class="no-image">
      <span class="no-image-icon">—</span>
      <p>该时效暂无出图结果</p>
      <small>选择绿色时效查看；图片由后端绘图生成</small>
    </div>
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

.no-image {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  width: 100%;
  height: 100%;
  color: #8aa0b4;
}
.no-image-icon {
  font-size: 48px;
  line-height: 1;
  color: #c6d4e0;
}
.no-image p {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: #6b8299;
}
.no-image small {
  font-size: 12px;
}
</style>
