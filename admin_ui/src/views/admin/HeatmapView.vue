<template>
  <div class="heatmap-view" :class="{ dark: isDark }">
    <div class="map-wrap">
      <div class="map-container" ref="mapContainer"></div>

      <!-- ✅ 全屏按钮移到右上角 -->
      <div class="fullscreen-btn" @click="toggleFullscreen" v-if="!isFullscreen">
        <el-icon><FullScreen /></el-icon>
      </div>

      <!-- 退出全屏按钮（仅全屏时显示） -->
      <div class="exit-fullscreen-btn" v-if="isFullscreen" @click="toggleFullscreen">
        <el-icon><Close /></el-icon>
      </div>

      <div class="map-info">
        <span>{{ heatPoints.length }} 个热力点 | 缩放 {{ zoom }} 级</span>
      </div>
      <div class="legend">
        <span class="legend-label">热</span>
        <div class="legend-bar"></div>
        <span class="legend-label">冷</span>
      </div>
    </div>

    <div class="side-panel">
      <div class="panel-body">
        <div class="block-card view-block">
          <div class="block-title">视图设置</div>
          <div class="ctrl-item">
            <el-switch v-model="heatmapVisible" active-text="热力图" @change="onToggleHeatmap" />
          </div>
          <div class="ctrl-item">
            <el-switch
              v-model="showBoundary"
              active-text="定位有效范围"
              @change="onToggleBoundary"
            />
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
        </div>

        <div class="block-card data-block">
          <div class="block-title">模拟数据</div>
          <div class="btn-item">
            <el-button @click="onGlobalSimulate" style="width: 100%">全局模拟</el-button>
            <span class="btn-desc">在灵山景区11个景点及路径间生成模拟签到点</span>
          </div>
          <div class="btn-item" v-if="lastBatchIds.length">
            <el-button @click="onUndoSimulate" class="undo-btn" style="width: 100%">撤销模拟</el-button>
            <span class="btn-desc" style="color: #e6a23c">撤回本次全局模拟的 {{ lastBatchIds.length }} 个签到点</span>
          </div>
          <div class="btn-item">
            <el-button @click="addingMode = !addingMode" style="width: 100%">
              {{ addingMode ? '停止添加' : '单点添加' }}
            </el-button>
            <span class="btn-desc" v-if="!addingMode">开启后点击地图任意位置签到</span>
            <span class="btn-desc active" v-else>点击地图即可添加，再次点击关闭</span>
          </div>
          <div class="btn-item">
            <el-button @click="onRefresh" :icon="RefreshRight" style="width: 100%"
              >刷新数据</el-button
            >
            <span class="btn-desc">从后端拉取最新签到数据</span>
          </div>
          <div class="btn-item">
            <el-button @click="onResetView" style="width: 100%">重置视角</el-button>
            <span class="btn-desc">地图回到灵山胜境中心位置</span>
          </div>
          <div class="btn-item">
            <el-button @click="onClearData" style="width: 100%">清空数据</el-button>
            <span class="btn-desc">删除数据库中所有签到记录</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, nextTick, computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import { RefreshRight, FullScreen, Close } from '@element-plus/icons-vue'
import { ElMessageBox, ElMessage } from 'element-plus'
import api from '@/api/request.js'
import axios from 'axios'
import L from 'leaflet'
import 'leaflet.heat'
import 'leaflet/dist/leaflet.css'

const route = useRoute()
const isDark = computed(() => route.path.startsWith('/myadmin2'))
const CENTER = { lat: 31.425, lng: 120.1 }
const DEFAULT_ZOOM = 16

const mapContainer = ref(null)
const heatmapVisible = ref(true)
const opacity = ref(70)
const radius = ref(35)
const blur = ref(20)
const zoom = ref(DEFAULT_ZOOM)
const heatPoints = ref([])
const addingMode = ref(false)
const showBoundary = ref(true)

// 新增：全屏状态
const isFullscreen = ref(false)

const DEFAULT_HEAT_INTENSITY = 0.6

let map = null
let heatLayer = null
let boundaryRect = null
let _simulating = false
const lastBatchIds = ref([])

function getCookie(name) {
  const match = document.cookie.match(new RegExp('(^| )' + name + '=([^;]+)'))
  return match ? decodeURIComponent(match[2]) : null
}

// 全屏功能
function toggleFullscreen() {
  const container = mapContainer.value
  if (!container) return

  if (!document.fullscreenElement) {
    container.requestFullscreen().catch((err) => {
      ElMessage.warning('全屏请求失败')
    })
  } else {
    document.exitFullscreen()
  }
}

// 监听全屏状态变化，更新 isFullscreen
const onFullscreenChange = () => {
  isFullscreen.value = !!document.fullscreenElement
}
document.addEventListener('fullscreenchange', onFullscreenChange)

function generateDemoHeatData() {
  const SCENIC_SPOTS = [
    { lat: 31.4301, lng: 120.0966, intensity: 0.7 },
    { lat: 31.4287, lng: 120.0974, intensity: 0.7 },
    { lat: 31.4277, lng: 120.0980, intensity: 0.7 },
    { lat: 31.4261, lng: 120.0993, intensity: 0.7 },
    { lat: 31.4246, lng: 120.1002, intensity: 0.7 },
    { lat: 31.4283, lng: 120.1023, intensity: 0.7 },
    { lat: 31.4246, lng: 120.1030, intensity: 0.7 },
    { lat: 31.4212, lng: 120.1026, intensity: 0.7 },
    { lat: 31.4243, lng: 120.0963, intensity: 0.7 },
    { lat: 31.4272, lng: 120.1026, intensity: 0.3 },
    { lat: 31.4234, lng: 120.1011, intensity: 0.7 },
  ]
  const points = []
  const spread = 0.0005
  // 景点周边密集点
  SCENIC_SPOTS.forEach(spot => {
    const count = Math.round(spot.intensity * 3)
    for (let i = 0; i < count; i++) {
      const lat = spot.lat + (Math.random() - 0.5) * spread
      const lng = spot.lng + (Math.random() - 0.5) * spread
      points.push({ lat, lng, intensity: Math.round(spot.intensity * (0.6 + Math.random() * 0.4) * 100) / 100 })
    }
  })
  // 景点间路径沿途撒点
  for (let a = 0; a < SCENIC_SPOTS.length; a++) {
    for (let b = a + 1; b < SCENIC_SPOTS.length; b++) {
      const from = SCENIC_SPOTS[a], to = SCENIC_SPOTS[b]
      const dist = Math.abs(to.lat - from.lat) + Math.abs(to.lng - from.lng)
      if (dist > 0.004) continue
      const n = Math.max(1, Math.round(1 * (0.005 / Math.max(0.001, dist))))
      for (let i = 0; i < n; i++) {
        const t = Math.random()
        const lat = from.lat + (to.lat - from.lat) * t + (Math.random() - 0.5) * spread * 0.6
        const lng = from.lng + (to.lng - from.lng) * t + (Math.random() - 0.5) * spread * 0.6
        const avgIntensity = (from.intensity + to.intensity) / 2 * (0.4 + Math.random() * 0.3)
        points.push({ lat, lng, intensity: Math.round(avgIntensity * 100) / 100 })
      }
    }
  }
  return points
}

function initMap() {
  const tileUrl =
    'https://webrd0{s}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}'
  map = L.map(mapContainer.value, {
    center: [CENTER.lat, CENTER.lng],
    zoom: DEFAULT_ZOOM,
    zoomControl: false,
    attributionControl: false,
  })
  L.tileLayer(tileUrl, { subdomains: ['1', '2', '3', '4'], maxZoom: 18 }).addTo(map)
  map.on('zoomend', () => {
    zoom.value = map.getZoom()
  })

  boundaryRect = L.rectangle(
    [
      [31.415, 120.088],
      [31.435, 120.112],
    ],
    { color: '#E74C3C', weight: 2, dashArray: '8 4', fill: false, interactive: false },
  )
    .bindTooltip('有效坐标范围', { permanent: false })
    .addTo(map)

  map.on('click', (e) => {
    if (!addingMode.value) return
    const { lat, lng } = e.latlng
    ElMessageBox.confirm(
      `在 (${lat.toFixed(6)}, ${lng.toFixed(6)}) 添加模拟签到？`,
      '模拟用户签到',
      { confirmButtonText: '确认添加', cancelButtonText: '取消', type: 'info' },
    )
      .then(async () => {
        try {
          await api.post('/api/heatmap/checkin/', { latitude: lat, longitude: lng })
          ElMessage.success('签到点已添加')
          refreshData()
        } catch (e) {
          ElMessage.warning(e.response?.data?.detail || '添加失败')
        }
      })
      .catch(() => {})
  })

  refreshData()
}

async function refreshData() {
  try {
    const res = await api.get('/api/heatmap/checkins/public/?page_size=500')
    if (res.results && res.results.length > 0) {
      heatPoints.value = res.results.map((p) => ({
        lat: p.latitude,
        lng: p.longitude,
        intensity: DEFAULT_HEAT_INTENSITY,
      }))
      renderHeatLayer(heatPoints.value)
      return
    }
  } catch (e) {
    ElMessage.warning('后端未连接，使用模拟数据')
  }
  heatPoints.value = generateDemoHeatData()
  renderHeatLayer(heatPoints.value)
}

function renderHeatLayer(points) {
  if (heatLayer) {
    map.removeLayer(heatLayer)
    heatLayer = null
  }
  if (!points.length || !heatmapVisible.value) return
  heatLayer = L.heatLayer(
    points.map((p) => [p.lat, p.lng, p.intensity]),
    {
      radius: radius.value,
      blur: blur.value,
      maxZoom: 18,
      max: 1.0,
      gradient: {
        0.0: '#0000ff',
        0.25: '#00ffff',
        0.5: '#00ff00',
        0.75: '#ffff00',
        1.0: '#ff0000',
      },
      minOpacity: (opacity.value / 100) * 0.3,
    },
  ).addTo(map)
}

function onToggleHeatmap(val) {
  if (val) renderHeatLayer(heatPoints.value)
  else if (heatLayer) {
    map.removeLayer(heatLayer)
    heatLayer = null
  }
}
function onToggleBoundary(val) {
  if (val && boundaryRect) boundaryRect.addTo(map)
  else if (boundaryRect) map.removeLayer(boundaryRect)
}
function onOpacityChange() {
  if (heatLayer) heatLayer.setOptions({ minOpacity: (opacity.value / 100) * 0.3 })
}
function onRadiusChange() {
  renderHeatLayer(heatPoints.value)
}
function onBlurChange() {
  renderHeatLayer(heatPoints.value)
}
function onRefresh() {
  refreshData()
}
function onResetView() {
  map.setView([CENTER.lat, CENTER.lng], DEFAULT_ZOOM)
}

async function onGlobalSimulate() {
  if (_simulating) return
  _simulating = true
  try {
    await ElMessageBox.confirm(
      '将在景区11个景点及路径间批量生成模拟签到点，确定继续？',
      '全局模拟',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'info' },
    )
  } catch {
    _simulating = false
    return
  }
  const points = generateDemoHeatData()
  try {
    const res = await api.post('/api/heatmap/checkin/batch/', { points })
    ElMessage.success(`已生成 ${res.created} 个模拟签到点`)
    lastBatchIds.value = res.ids || []
    refreshData()
  } catch {
    ElMessage.error('批量生成失败')
  }
  _simulating = false
}

async function onUndoSimulate() {
  if (!lastBatchIds.value.length) return
  try {
    await ElMessageBox.confirm(
      `确定撤销本次全局模拟（共 ${lastBatchIds.value.length} 个签到点）？`,
      '撤销模拟',
      { confirmButtonText: '确定撤销', cancelButtonText: '取消', type: 'warning' },
    )
  } catch { return }
  try {
    const res = await api.post('/api/heatmap/checkin/batch/undo/', { ids: lastBatchIds.value })
    ElMessage.success(`已撤销 ${res.deleted} 个签到点`)
    lastBatchIds.value = []
    refreshData()
  } catch {
    ElMessage.error('撤销失败')
  }
}

async function onClearData() {
  let password = ''
  try {
    const result = await ElMessageBox.prompt('请输入管理员密码以确认清空', '确认清空', {
      confirmButtonText: '确认清空',
      cancelButtonText: '取消',
      type: 'warning',
      inputType: 'password',
      inputPlaceholder: '请输入密码',
      inputValidator(val) {
        if (!val) return '密码不能为空'
        return true
      },
    })
    password = result.value
  } catch {
    return
  }
  let telephone = ''
  try {
    const userInfo = JSON.parse(getCookie('user_info') || '{}')
    telephone = userInfo.telephone || ''
  } catch {
    telephone = ''
  }
  try {
    await axios.post('/api/users/login/', { telephone, password }, { timeout: 5000 })
  } catch (e) {
    ElMessage.error(e.response?.data?.message || '密码错误')
    return
  }
  try {
    await api.delete('/api/heatmap/checkins/clear/')
    ElMessage.success('数据已清空')
    refreshData()
  } catch {
    ElMessage.error('清空失败')
  }
}

onMounted(async () => {
  await nextTick()
  initMap()
})
onBeforeUnmount(() => {
  if (map) {
    map.remove()
    map = null
  }
  document.removeEventListener('fullscreenchange', onFullscreenChange)
})
</script>

<style scoped>
.heatmap-view {
  display: flex;
  height: calc(100vh - 100px);
  gap: 0;
}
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

/* ✅ 全屏按钮移到右上角 */
.fullscreen-btn {
  position: absolute;
  top: 12px;
  right: 12px;
  width: 34px;
  height: 34px;
  background: rgba(0, 0, 0, 0.7);
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  cursor: pointer;
  z-index: 1000;
  transition: background 0.2s;
}
.fullscreen-btn:hover {
  background: rgba(0, 0, 0, 0.9);
}

/* 退出全屏按钮 */
.exit-fullscreen-btn {
  position: absolute;
  top: 12px;
  right: 12px;
  width: 34px;
  height: 34px;
  background: rgba(0, 0, 0, 0.7);
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  cursor: pointer;
  z-index: 1000;
  transition: background 0.2s;
}
.exit-fullscreen-btn:hover {
  background: rgba(0, 0, 0, 0.9);
}

.map-info {
  position: absolute;
  top: 12px;
  right: 60px; /* 给按钮腾出位置 */
  background: rgba(0, 0, 0, 0.7);
  padding: 6px 14px;
  border-radius: 6px;
  z-index: 1000;
  display: flex;
  align-items: center;
  height: 28px;
}
.map-info span {
  font-size: 12px;
  color: rgba(255, 255, 255, 0.85);
}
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
.side-panel {
  width: 240px;
  flex-shrink: 0;
  background: #fff;
  border-left: 1px solid #ebeef5;
  display: flex;
  flex-direction: column;
  overflow-y: auto;
}
.panel-body {
  padding: 16px;
  flex: 1;
}
.block-card {
  padding: 16px;
  border-radius: 10px;
  margin-bottom: 14px;
}
.view-block,
.data-block {
  background: #fff;
  border: 2px solid #dcdfe6;
}
.block-title {
  font-size: 13px;
  font-weight: 600;
  color: #909399;
  margin-bottom: 12px;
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
.btn-item {
  margin-bottom: 12px;
}
.btn-desc {
  display: block;
  margin-top: 4px;
  font-size: 11px;
  color: #f56c6c;
  text-align: center;
  line-height: 1.4;
}
.btn-desc.active {
  color: #e6a23c;
}
.data-block :deep(.el-button) {
  border-width: 2px;
  border-color: #409eff;
  background: #409eff;
  color: #fff;
}
.data-block :deep(.el-button:hover) {
  background: #66b1ff;
  border-color: #66b1ff;
}
.data-block :deep(.el-button:active) {
  background: #3a8ee6;
}
.data-block :deep(.undo-btn.el-button) {
  border-color: #e6a23c;
  background: #e6a23c;
  color: #fff;
}
.data-block :deep(.undo-btn.el-button:hover) {
  background: #ebb563;
  border-color: #ebb563;
}
.data-block :deep(.undo-btn.el-button:active) {
  background: #cf9236;
}

/* 暗黑模式 */
.dark .side-panel {
  background: #1e1e1e;
  border-color: #333;
}
.dark .view-block,
.dark .data-block {
  background: #252525;
  border-color: #444;
}
.dark .block-title {
  color: #aaa;
}
.dark .ctrl-label {
  color: #bbb;
}
</style>
