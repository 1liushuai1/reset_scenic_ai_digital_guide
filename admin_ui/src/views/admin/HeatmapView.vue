<template>
  <div class="heatmap-view">
    <!-- 地图占满左侧 -->
    <div class="map-wrap">
      <div class="map-container" ref="mapContainer"></div>
      <!-- 图例 -->
      <div class="legend">
        <span class="legend-label">热</span>
        <div class="legend-bar"></div>
        <span class="legend-label">冷</span>
      </div>
    </div>

    <!-- 右侧控制面板 -->
    <div class="side-panel">
      <div class="panel-header">
        <h3>🔥 景区热力图</h3>
        <p>灵山胜境人流热力分布</p>
        <p class="panel-info">{{ heatPoints.length }} 个热力点 | 缩放 {{ zoom }} 级</p>
      </div>

      <div class="panel-body">
        <div class="ctrl-item">
          <el-switch v-model="heatmapVisible" active-text="热力图" @change="onToggleHeatmap" />
        </div>

        <div class="ctrl-item">
          <span class="ctrl-label">透明度</span>
          <el-slider
            v-model="opacity"
            :min="20"
            :max="100"
            :show-tooltip="false"
            @input="onOpacityChange"
          />
        </div>

        <div class="ctrl-item">
          <span class="ctrl-label">半径</span>
          <el-slider
            v-model="radius"
            :min="15"
            :max="80"
            :show-tooltip="false"
            @input="onRadiusChange"
          />
        </div>

        <div class="ctrl-item">
          <span class="ctrl-label">模糊度</span>
          <el-slider
            v-model="blur"
            :min="10"
            :max="50"
            :show-tooltip="false"
            @input="onBlurChange"
          />
        </div>

        <el-divider />

        <el-button type="primary" @click="onRefresh" :icon="RefreshRight" style="width: 100%">
          刷新数据
        </el-button>

        <el-button @click="onResetView" style="width: 100%; margin-top: 8px">
          重置视角
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, nextTick, computed } from 'vue'
import { useRoute } from 'vue-router'
import { RefreshRight } from '@element-plus/icons-vue'
import axios from 'axios'
import L from 'leaflet'
import 'leaflet.heat'
import 'leaflet/dist/leaflet.css'

const route = useRoute()
const isDark = computed(() => route.path.startsWith('/myadmin2'))

const CENTER = { lat: 31.425, lng: 120.10 }
const DEFAULT_ZOOM = 16

const mapContainer = ref(null)
const heatmapVisible = ref(true)
const opacity = ref(70)
const radius = ref(35)
const blur = ref(20)
const zoom = ref(DEFAULT_ZOOM)
const heatPoints = ref([])

let map = null
let heatLayer = null

// ============ 模拟数据 ============

function generateDemoHeatData(centerLat, centerLng, count = 40) {
  const points = []
  const hotspots = [
    { latOffset: 0,      lngOffset: 0,       intensity: 0.95, spread: 0.0003 },
    { latOffset: 0.002,  lngOffset: 0.001,   intensity: 0.85, spread: 0.0004 },
    { latOffset: -0.001, lngOffset: 0.002,   intensity: 0.78, spread: 0.00035 },
    { latOffset: 0.0015, lngOffset: -0.001,  intensity: 0.7,  spread: 0.0005 },
    { latOffset: -0.002, lngOffset: -0.0015, intensity: 0.65, spread: 0.0004 },
    { latOffset: 0.003,  lngOffset: 0.002,   intensity: 0.6,  spread: 0.0003 },
    { latOffset: -0.003, lngOffset: 0.0015,  intensity: 0.55, spread: 0.00045 },
    { latOffset: 0.001,  lngOffset: 0.003,   intensity: 0.5,  spread: 0.0005 },
  ]

  hotspots.forEach(hotspot => {
    const n = Math.floor(count / hotspots.length)
    for (let i = 0; i < n; i++) {
      const lat = centerLat + hotspot.latOffset + (Math.random() - 0.5) * hotspot.spread * 4
      const lng = centerLng + hotspot.lngOffset + (Math.random() - 0.5) * hotspot.spread * 4
      points.push({ lat, lng, intensity: Math.round(hotspot.intensity * (0.6 + Math.random() * 0.4) * 100) / 100 })
    }
  })
  return points
}

// ============ 地图 ============

function initMap() {
  const tileUrl = 'https://webrd0{s}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}'

  map = L.map(mapContainer.value, {
    center: [CENTER.lat, CENTER.lng],
    zoom: DEFAULT_ZOOM,
    zoomControl: false,
    attributionControl: false,
  })

  L.tileLayer(tileUrl, {
    subdomains: ['1', '2', '3', '4'],
    maxZoom: 18,
  }).addTo(map)

  map.on('zoomend', () => { zoom.value = map.getZoom() })

  refreshData()
}

async function refreshData() {
  // 先尝试从后端获取真实数据
  try {
    const res = await axios.get('/api/heatmap/checkins/public/?page_size=500')
    if (res.data && res.data.results && res.data.results.length > 0) {
      // 真实数据：每个签到点强度固定，leaflet.heat 自动根据密度渲染
      heatPoints.value = res.data.results.map(p => ({
        lat: p.latitude,
        lng: p.longitude,
        intensity: 0.6,
      }))
      renderHeatLayer(heatPoints.value)
      return
    }
  } catch (e) {
    console.log('获取真实热力图数据失败，使用模拟数据')
  }
  // 无真实数据时用模拟数据兜底
  heatPoints.value = generateDemoHeatData(CENTER.lat, CENTER.lng, 40)
  renderHeatLayer(heatPoints.value)
}

// ============ 热力图层 ============

function renderHeatLayer(points) {
  if (heatLayer) { map.removeLayer(heatLayer); heatLayer = null }
  if (!points.length || !heatmapVisible.value) return

  heatLayer = L.heatLayer(points.map(p => [p.lat, p.lng, p.intensity]), {
    radius: radius.value,
    blur: blur.value,
    maxZoom: 18,
    max: 1.0,
    gradient: { 0.0: '#0000ff', 0.25: '#00ffff', 0.5: '#00ff00', 0.75: '#ffff00', 1.0: '#ff0000' },
    minOpacity: opacity.value / 100 * 0.3,
  }).addTo(map)
}

// ============ 控制 ============

function onToggleHeatmap(val) {
  if (val) renderHeatLayer(heatPoints.value)
  else if (heatLayer) { map.removeLayer(heatLayer); heatLayer = null }
}

function onOpacityChange() { if (heatLayer) heatLayer.setOptions({ minOpacity: opacity.value / 100 * 0.3 }) }
function onRadiusChange() { renderHeatLayer(heatPoints.value) }
function onBlurChange() { renderHeatLayer(heatPoints.value) }

function onRefresh() { refreshData() }

function onResetView() {
  map.setView([CENTER.lat, CENTER.lng], DEFAULT_ZOOM)
}

// ============ 生命周期 ============

onMounted(async () => {
  await nextTick()
  initMap()
})

onBeforeUnmount(() => {
  if (map) { map.remove(); map = null }
})
</script>

<style scoped>
.heatmap-view {
  display: flex;
  height: calc(100vh - 100px);
  gap: 0;
}

/* 地图区域 */
.map-wrap {
  flex: 1;
  position: relative;
  min-width: 0;
}

.map-container {
  width: 100%;
  height: 100%;
  background: #e8e4db;
}

/* 图例 */
.legend {
  position: absolute;
  right: 12px;
  top: 50%;
  transform: translateY(-50%);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 8px 7px;
  background: rgba(0, 0, 0, 0.75);
  border-radius: 10px;
  z-index: 1000;
}
.legend-label {
  font-size: 10px;
  color: rgba(255, 255, 255, 0.7);
}
.legend-bar {
  width: 10px;
  height: 140px;
  border-radius: 5px;
  background: linear-gradient(180deg, #f00, #ff0, #0f0, #0ff, #00f);
}

/* 右侧面板 */
.side-panel {
  width: 240px;
  flex-shrink: 0;
  background: #fff;
  border-left: 1px solid #ebeef5;
  display: flex;
  flex-direction: column;
  overflow-y: auto;
}

:deep(.dark) .side-panel,
.side-panel.dark {
  background: #1e1e1e;
  border-color: #333;
}

.panel-header {
  padding: 20px 16px 12px;
  border-bottom: 1px solid #ebeef5;
}
.panel-header h3 {
  margin: 0 0 4px;
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}
.panel-header p {
  margin: 0;
  font-size: 12px;
  color: #909399;
}
.panel-info {
  margin-top: 8px !important;
  font-size: 12px;
  color: #c0c4cc !important;
}

.panel-body {
  padding: 16px;
  flex: 1;
}

.ctrl-item {
  margin-bottom: 18px;
}
.ctrl-label {
  display: block;
  font-size: 13px;
  color: #606266;
  margin-bottom: 6px;
}

/* 暗色模式适配 */
:deep(.dark) .panel-header h3,
:deep(.dark) .panel-header p,
:deep(.dark) .panel-info,
:deep(.dark) .ctrl-label {
  color: #c0c4cc !important;
}
:deep(.dark) .side-panel,
:deep(.dark) .side-panel .el-divider {
  border-color: #4c4d4f;
}
</style>
