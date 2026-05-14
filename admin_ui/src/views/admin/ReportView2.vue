<template>
  <div class="report-view" ref="scrollContainer">
    <div class="page-header">
      <h2>数据分析报告</h2>
      <p>分析用户交互数据，展示高频话题和情感趋势</p>
    </div>

    <!-- 日期选择 -->
    <div class="neon-border">
      <el-card class="filter-card" shadow="never">
        <template #header>
          <div class="card-header">
            <span>筛选条件</span>
          </div>
        </template>

        <div class="filter-form">
          <el-form :inline="true" :model="filterForm">
            <el-form-item label="开始日期">
              <el-date-picker
                v-model="filterForm.startDate"
                type="date"
                placeholder="选择开始日期"
                :value-format="dateFormat"
              />
            </el-form-item>
            <el-form-item label="结束日期">
              <el-date-picker
                v-model="filterForm.endDate"
                type="date"
                placeholder="选择结束日期"
                :value-format="dateFormat"
              />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="loading" @click="fetchReportData">
                生成报告
              </el-button>
              <el-button @click="resetFilter">重置</el-button>
            </el-form-item>
          </el-form>
        </div>

        <div class="date-range-info" v-if="reportData.date_range">
          <el-tag type="info">
            数据范围：{{ reportData.date_range.start }} 至 {{ reportData.date_range.end }}
          </el-tag>
        </div>

        <!-- ✅ 加装：无数据提示 -->
        <el-alert
          v-if="reportData.date_range && !hasData && !loading"
          title="该日期范围内暂无交互数据，请调整筛选条件后重试。"
          type="warning"
          show-icon
          :closable="false"
          style="margin-top: 12px"
        />
      </el-card>
    </div>

    <!-- 情感趋势 3D 柱状图 -->
    <div class="neon-border">
      <el-card class="chart-card" shadow="never">
        <template #header>
          <div class="card-header">
            <span>情感趋势分析 (3D柱状图)</span>
            <el-button link :icon="Refresh" @click="refreshEmotionChart"> 刷新 </el-button>
          </div>
        </template>

        <div class="chart-container" @wheel.prevent="handleChartWheel">
          <div ref="emotionChartRef" style="width: 100%; height: 500px"></div>
        </div>

        <div class="chart-description">
          <p>展示不同日期的情感分布情况，x轴为日期，y轴为情感类型，z轴为数量</p>
        </div>
      </el-card>
    </div>

    <!-- 热门话题 3D 散点图 -->
    <div class="neon-border">
      <el-card class="chart-card" shadow="never">
        <template #header>
          <div class="card-header">
            <span>热门话题分析 (3D散点图)</span>
            <el-button link :icon="Refresh" @click="refreshTopicChart"> 刷新 </el-button>
          </div>
        </template>

        <div class="chart-container" @wheel.prevent="handleChartWheel">
          <div ref="topicChartRef" style="width: 100%; height: 500px"></div>
        </div>

        <div class="chart-description">
          <p>展示高频话题的分布情况，点的大小表示出现频率，颜色表示话题类别</p>
        </div>
      </el-card>
    </div>

    <!-- 分析建议 -->
    <div class="neon-border">
      <el-card class="suggestions-card" shadow="never">
        <template #header>
          <div class="card-header">
            <span>分析建议</span>
          </div>
        </template>

        <div class="suggestions-content">
          <el-alert
            v-if="!reportData.suggestions || reportData.suggestions.length === 0"
            title="暂无建议"
            type="info"
            show-icon
            :closable="false"
          />
          <div v-else class="suggestion-list">
            <div
              v-for="(suggestion, index) in reportData.suggestions"
              :key="index"
              class="suggestion-item"
            >
              <el-icon class="suggestion-icon"><ChatDotRound /></el-icon>
              <span>{{ suggestion }}</span>
            </div>
          </div>
        </div>
      </el-card>
    </div>

    <!-- 数据表格 -->
    <div class="neon-border">
      <el-card class="data-table-card" shadow="never">
        <template #header>
          <div class="card-header">
            <span>详细数据</span>
            <!-- ✅ 加装：导出按钮增加 loading 状态 -->
            <el-button link :loading="exporting" @click="exportData">
              <el-icon><Download /></el-icon>
              导出数据
            </el-button>
          </div>
        </template>

        <el-tabs v-model="activeTab">
          <el-tab-pane label="情感趋势数据" name="emotion">
            <el-table :data="emotionTableData" style="width: 100%" stripe border>
              <el-table-column prop="date" label="日期" width="120" />
              <el-table-column prop="emotion" label="情感类型" width="120" />
              <el-table-column prop="count" label="出现次数" width="100" />
              <el-table-column prop="percentage" label="占比" width="100">
                <template #default="{ row }"> {{ row.percentage }}% </template>
              </el-table-column>
            </el-table>
          </el-tab-pane>

          <el-tab-pane label="热门话题数据" name="topics">
            <el-table :data="reportData.hot_topics" style="width: 100%" stripe border>
              <el-table-column prop="word" label="关键词" width="150" />
              <el-table-column prop="count" label="出现次数" width="100" />
              <el-table-column label="频率" width="120">
                <template #default="{ row }">
                  <el-progress
                    :percentage="calculateTopicPercentage(row.count)"
                    :show-text="false"
                  />
                  {{ calculateTopicPercentage(row.count).toFixed(1) }}%
                </template>
              </el-table-column>
            </el-table>
          </el-tab-pane>
        </el-tabs>
      </el-card>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, nextTick, computed, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, Download, ChatDotRound } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import 'echarts-gl'
import * as XLSX from 'xlsx' // ✅ 加装：导入 XLSX
import { getReport } from '@/api/admin'

// 筛选表单
const filterForm = reactive({
  startDate: '',
  endDate: '',
})
const dateFormat = 'YYYY-MM-DD'
const loading = ref(false)
const exporting = ref(false) // ✅ 加装：导出 loading

// 报告数据
const reportData = reactive({
  date_range: null,
  hot_topics: [],
  emotion_trend: {},
  suggestions: [],
})

// 图表引用
const emotionChartRef = ref(null)
const topicChartRef = ref(null)
const scrollContainer = ref(null)
let emotionChart = null
let topicChart = null
let resizeHandler = null

// 标签页
const activeTab = ref('emotion')

// ✅ 加装：计算情感表格数据
const emotionTableData = computed(() => {
  const data = []
  if (!reportData.emotion_trend) return data

  let total = 0
  for (const date in reportData.emotion_trend) {
    for (const emotion in reportData.emotion_trend[date]) {
      total += reportData.emotion_trend[date][emotion]
    }
  }

  for (const date in reportData.emotion_trend) {
    for (const emotion in reportData.emotion_trend[date]) {
      const count = reportData.emotion_trend[date][emotion]
      const percentage = total > 0 ? ((count / total) * 100).toFixed(2) : 0
      data.push({ date, emotion, count, percentage })
    }
  }
  return data
})

// ✅ 加装：是否有数据
const hasData = computed(() => {
  const hasTopics = reportData.hot_topics && reportData.hot_topics.length > 0
  const hasEmotion = reportData.emotion_trend && Object.keys(reportData.emotion_trend).length > 0
  return hasTopics || hasEmotion
})

// ✅ 加装：计算话题百分比
function calculateTopicPercentage(count) {
  if (!reportData.hot_topics || reportData.hot_topics.length === 0) return 0
  const total = reportData.hot_topics.reduce((sum, topic) => sum + topic.count, 0)
  return total > 0 ? (count / total) * 100 : 0
}

// ✅ 加装：图表区域滚轮接管（保持科幻版原有）
function handleChartWheel(event) {
  if (!scrollContainer.value) return
  const delta = event.deltaY
  scrollContainer.value.scrollTop += delta
}

// 获取报告数据
async function fetchReportData() {
  if (!filterForm.startDate || !filterForm.endDate) {
    ElMessage.warning('请选择开始日期和结束日期')
    return
  }

  if (new Date(filterForm.startDate) > new Date(filterForm.endDate)) {
    ElMessage.warning('开始日期不能晚于结束日期')
    return
  }

  loading.value = true
  try {
    const response = await getReport({ startDate: filterForm.startDate, endDate: filterForm.endDate })
    Object.assign(reportData, response)
    localStorage.setItem('report_date_range', JSON.stringify({
      start: filterForm.startDate,
      end: filterForm.endDate,
    }))
    ElMessage.success('报告生成成功')

    nextTick(() => {
      renderEmotionChart()
      renderTopicChart()
    })
  } catch (error) {
    ElMessage.error(`生成报告失败: ${error.message || '未知错误'}`)
  } finally {
    loading.value = false
  }
}

// 重置筛选
function resetFilter() {
  const today = new Date()
  const weekAgo = new Date(today)
  weekAgo.setDate(today.getDate() - 7)

  filterForm.startDate = formatDate(weekAgo)
  filterForm.endDate = formatDate(today)

  fetchReportData()
}

function formatDate(date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

// 渲染情感趋势3D柱状图（已整合禁用缩放 + 霓虹配色）
function renderEmotionChart() {
  if (!emotionChartRef.value) return

  if (emotionChart) emotionChart.dispose()
  emotionChart = echarts.init(emotionChartRef.value)

  const dates = Object.keys(reportData.emotion_trend || {}).sort()
  const emotions = new Set()
  const seriesData = []

  dates.forEach((date) => {
    const dayData = reportData.emotion_trend[date] || {}
    Object.keys(dayData).forEach((emotion) => emotions.add(emotion))
  })
  const emotionList = Array.from(emotions)

  dates.forEach((date, dateIndex) => {
    emotionList.forEach((emotion, emotionIndex) => {
      const value = reportData.emotion_trend[date]?.[emotion] || 0
      if (value > 0) seriesData.push([dateIndex, emotionIndex, value])
    })
  })

  const option = {
    backgroundColor: 'transparent',
    tooltip: {
      backgroundColor: 'rgba(10, 30, 60, 0.95)',
      borderColor: '#00f0ff',
      borderWidth: 2,
      textStyle: { color: '#fff' },
      formatter: (params) => {
        const date = dates[params.value[0]]
        const emotion = emotionList[params.value[1]]
        const value = params.value[2]
        return `${date}<br/>${emotion}: ${value}次`
      },
    },
    visualMap: {
      max: seriesData.length ? Math.max(...seriesData.map((item) => item[2])) : 0, // ✅ 防止空数组
      inRange: { color: ['#00f0ff', '#91cc75', '#fac858', '#ee6666', '#ff00ff'] },
    },
    xAxis3D: {
      type: 'category',
      data: dates,
      name: '日期',
      axisLabel: { interval: 0, rotate: 45, color: '#eef5ff', fontWeight: 'bold' },
      axisLine: { lineStyle: { color: '#00f0ff', width: 2 } },
      nameTextStyle: { color: '#00f0ff', fontSize: 14, fontWeight: 'bold' },
    },
    yAxis3D: {
      type: 'category',
      data: emotionList,
      name: '情感类型',
      axisLabel: { color: '#eef5ff', fontWeight: 'bold' },
      axisLine: { lineStyle: { color: '#00f0ff', width: 2 } },
      nameTextStyle: { color: '#00f0ff', fontSize: 14, fontWeight: 'bold' },
    },
    zAxis3D: {
      type: 'value',
      name: '数量',
      axisLabel: { color: '#eef5ff', fontWeight: 'bold' },
      axisLine: { lineStyle: { color: '#00f0ff', width: 2 } },
      nameTextStyle: { color: '#00f0ff', fontSize: 14, fontWeight: 'bold' },
    },
    grid3D: {
      boxWidth: 200,
      boxDepth: 80,
      viewControl: {
        distance: 300,
        zoomSensitivity: 0,
        rotateSensitivity: 1,
        panSensitivity: 0,
      },
      light: { main: { intensity: 1.2 }, ambient: { intensity: 0.3 } },
      axisPointer: { lineStyle: { color: '#00f0ff', width: 2 } },
    },
    series: [
      {
        type: 'bar3D',
        data: seriesData,
        shading: 'lambert',
        label: { show: false },
      },
    ],
  }
  emotionChart.setOption(option)
}

// 渲染热门话题3D散点图
function renderTopicChart() {
  if (!topicChartRef.value) return

  if (topicChart) topicChart.dispose()
  topicChart = echarts.init(topicChartRef.value)

  const topics = reportData.hot_topics || []
  if (topics.length === 0) {
    topicChart.setOption({
      title: { text: '暂无数据', left: 'center', top: 'center', textStyle: { color: '#fff' } },
      backgroundColor: 'transparent',
    })
    return
  }

  const data = topics.map((topic, index) => ({
    name: topic.word,
    value: [Math.random() * 100, Math.random() * 100, Math.random() * 100, topic.count, index],
    count: topic.count,
  }))

  const option = {
    backgroundColor: 'transparent',
    tooltip: {
      backgroundColor: 'rgba(10, 30, 60, 0.95)',
      borderColor: '#00f0ff',
      borderWidth: 2,
      textStyle: { color: '#fff' },
      formatter: (params) => `${params.data.name}<br/>出现次数: ${params.data.count}`,
    },
    visualMap: {
      show: false,
      dimension: 4,
      inRange: { color: ['#00f0ff', '#91cc75', '#fac858', '#ee6666', '#ff00ff'] },
    },
    xAxis3D: {
      type: 'value',
      name: 'X',
      axisLabel: { color: '#eef5ff', fontWeight: 'bold' },
      axisLine: { lineStyle: { color: '#00f0ff', width: 2 } },
      nameTextStyle: { color: '#00f0ff', fontSize: 14, fontWeight: 'bold' },
    },
    yAxis3D: {
      type: 'value',
      name: 'Y',
      axisLabel: { color: '#eef5ff', fontWeight: 'bold' },
      axisLine: { lineStyle: { color: '#00f0ff', width: 2 } },
      nameTextStyle: { color: '#00f0ff', fontSize: 14, fontWeight: 'bold' },
    },
    zAxis3D: {
      type: 'value',
      name: 'Z',
      axisLabel: { color: '#eef5ff', fontWeight: 'bold' },
      axisLine: { lineStyle: { color: '#00f0ff', width: 2 } },
      nameTextStyle: { color: '#00f0ff', fontSize: 14, fontWeight: 'bold' },
    },
    grid3D: {
      viewControl: {
        distance: 300,
        zoomSensitivity: 0,
        rotateSensitivity: 1,
        panSensitivity: 0,
      },
      axisPointer: { lineStyle: { color: '#00f0ff', width: 2 } },
    },
    series: [
      {
        type: 'scatter3D',
        data: data,
        symbolSize: (val) => Math.sqrt(val[3]) * 5,
        itemStyle: { opacity: 0.8, color: '#00f0ff' },
      },
    ],
  }
  topicChart.setOption(option)
}

// 刷新图表
function refreshEmotionChart() {
  renderEmotionChart()
}
function refreshTopicChart() {
  renderTopicChart()
}

// ✅ 加装：完整导出 Excel 功能
function exportData() {
  if (!hasData.value) {
    ElMessage.warning('无数据可导出，请先生成报告')
    return
  }

  exporting.value = true
  try {
    const wb = XLSX.utils.book_new()

    // Sheet1: 情感趋势
    const emotionRows = emotionTableData.value.map((row) => ({
      日期: row.date,
      情感类型: row.emotion,
      出现次数: row.count,
      '占比(%)': Number(row.percentage),
    }))
    const emotionSheet = emotionRows.length
      ? XLSX.utils.json_to_sheet(emotionRows)
      : XLSX.utils.aoa_to_sheet([['日期', '情感类型', '出现次数', '占比(%)'], ['（无数据）']])
    XLSX.utils.book_append_sheet(wb, emotionSheet, '情感趋势')

    // Sheet2: 热门话题
    const topics = reportData.hot_topics || []
    const topicRows = topics.map((t) => ({
      关键词: t.word,
      出现次数: t.count,
      '频率(%)': parseFloat(calculateTopicPercentage(t.count).toFixed(1)),
    }))
    const topicSheet = topicRows.length
      ? XLSX.utils.json_to_sheet(topicRows)
      : XLSX.utils.aoa_to_sheet([['关键词', '出现次数', '频率(%)'], ['（无数据）']])
    XLSX.utils.book_append_sheet(wb, topicSheet, '热门话题')

    const now = new Date()
    const stamp = `${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, '0')}${String(now.getDate()).padStart(2, '0')}`
    XLSX.writeFile(wb, `数据分析报告_${stamp}.xlsx`)
    ElMessage.success('导出成功')
  } catch (e) {
    ElMessage.error(`导出失败: ${e.message || '未知错误'}`)
  } finally {
    exporting.value = false
  }
}

// ✅ 窗口 resize 处理
function handleResize() {
  if (emotionChart) emotionChart.resize()
  if (topicChart) topicChart.resize()
}

// 生命周期
onMounted(() => {
  resetFilter()
  resizeHandler = handleResize
  window.addEventListener('resize', resizeHandler)
})

onUnmounted(() => {
  if (emotionChart) emotionChart.dispose()
  if (topicChart) topicChart.dispose()
  if (resizeHandler) window.removeEventListener('resize', resizeHandler)
})
</script>

<style scoped>
/* ========== 仪表盘同款：深邃星空霓虹背景 ========== */
.report-view {
  height: calc(100vh - 60px);
  overflow-y: auto;
  padding: 24px;
  box-sizing: border-box;
  background: radial-gradient(
    circle at 30% 10%,
    rgba(0, 30, 60, 0.9) 0%,
    rgba(5, 10, 30, 0.95) 60%,
    #020617 100%
  );
  position: relative;
  color: #ffffff;
}

/* 动态星空光点 */
.report-view::before {
  content: '';
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background-image:
    radial-gradient(2px 2px at 20% 30%, #00f0ff, rgba(0, 0, 0, 0)),
    radial-gradient(2px 2px at 80% 70%, #ff00ff, rgba(0, 0, 0, 0)),
    radial-gradient(1px 1px at 40% 90%, #ffffff, rgba(0, 0, 0, 0)),
    radial-gradient(3px 3px at 90% 20%, #00f0ff, rgba(0, 0, 0, 0));
  background-size:
    200px 200px,
    300px 300px,
    250px 250px,
    400px 400px;
  background-repeat: no-repeat;
  opacity: 0.3;
  pointer-events: none;
  animation: starMove 20s linear infinite;
  z-index: 0;
}
@keyframes starMove {
  0% {
    background-position:
      0% 0%,
      0% 0%,
      0% 0%,
      0% 0%;
  }
  100% {
    background-position:
      100% 100%,
      80% 60%,
      50% 80%,
      70% 30%;
  }
}

/* 霓虹滚动条 */
.report-view::-webkit-scrollbar {
  width: 8px;
}
.report-view::-webkit-scrollbar-track {
  background: rgba(10, 20, 40, 0.6);
  border-radius: 4px;
}
.report-view::-webkit-scrollbar-thumb {
  background: linear-gradient(180deg, #00f0ff, #ff00ff);
  border-radius: 4px;
  box-shadow: 0 0 8px #00f0ff;
}

/* 标题霓虹闪烁 */
.page-header {
  margin-bottom: 24px;
  position: relative;
  z-index: 2;
}
.page-header h2 {
  margin: 0 0 8px 0;
  color: #ffffff;
  font-size: 28px;
  font-weight: 700;
  text-shadow:
    0 0 10px #00f0ff,
    0 0 20px #00f0ff,
    0 0 30px #ff00ff;
  letter-spacing: 1px;
  animation: titleGlow 2s ease-in-out infinite alternate;
}
@keyframes titleGlow {
  from {
    text-shadow:
      0 0 5px #00f0ff,
      0 0 10px #ff00ff;
  }
  to {
    text-shadow:
      0 0 15px #00f0ff,
      0 0 25px #ff00ff,
      0 0 35px #00f0ff;
  }
}
.page-header p {
  margin: 0;
  color: #cfe6ff;
  font-size: 14px;
  letter-spacing: 1px;
}

/* 卡片容器 */
.neon-border {
  position: relative;
  border-radius: 16px;
  overflow: hidden;
  margin-bottom: 24px;
  transition:
    transform 0.3s ease,
    box-shadow 0.3s ease;
}
.neon-border:hover {
  transform: translateY(-4px);
  box-shadow: 0 0 20px rgba(0, 240, 255, 0.4);
}
:deep(.el-card) {
  background: transparent !important;
  border: none !important;
  box-shadow: none !important;
  position: relative;
  z-index: 2;
}
:deep(.el-card__header) {
  background: transparent !important;
  border-bottom: 1px solid rgba(0, 240, 255, 0.2) !important;
  color: #ffffff !important;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  color: #ffffff;
  font-size: 16px;
  font-weight: 600;
  text-shadow: 0 0 6px #00f0ff;
}

/* 表单样式 */
:deep(.el-form-item__label) {
  color: #cfe6ff !important;
}
:deep(.el-input__wrapper),
:deep(.el-date-picker__wrapper) {
  background: rgba(10, 20, 45, 0.6) !important;
  border: 1px solid rgba(0, 240, 255, 0.3) !important;
  color: #ffffff !important;
}
:deep(.el-input__inner),
:deep(.el-date-picker__input) {
  color: #ffffff !important;
}
.el-button {
  border-radius: 8px !important;
  padding: 8px 16px !important;
}

.chart-container {
  margin: 20px 0;
  border-radius: 12px;
  background: rgba(5, 10, 25, 0.4);
  padding: 8px;
}
.chart-description {
  margin-top: 15px;
  color: #90a0c0;
  font-size: 14px;
  text-align: center;
}

.suggestion-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px;
  background: rgba(10, 20, 45, 0.4) !important;
  border-radius: 6px;
  color: #cfe6ff;
}
.suggestion-icon {
  color: #00f0ff !important;
}

:deep(.el-tabs) {
  --el-tabs-text-color: #cfe6ff;
  --el-tabs-active-text-color: #00f0ff;
}
:deep(.el-tabs__item) {
  color: #cfe6ff !important;
}
:deep(.el-tabs__item.is-active) {
  color: #00f0ff !important;
}

/* 表格霓虹深色主题 */
:deep(.el-table),
:deep(.el-table__header),
:deep(.el-table__body),
:deep(.el-table__row),
:deep(.el-table__cell),
:deep(.el-table__body tr),
:deep(.el-table__body td),
:deep(.el-table th),
:deep(.el-table td),
:deep(.el-table thead),
:deep(.el-table thead tr),
:deep(.el-table thead th) {
  background-color: transparent !important;
}
:deep(.el-table th) {
  background: rgba(15, 25, 55, 0.7) !important;
  color: #00f0ff !important;
  border-bottom: 2px solid #00f0ff !important;
  text-shadow: 0 0 6px #00f0ff;
  font-weight: 600;
}
:deep(.el-table--striped .el-table__row--striped td) {
  background-color: rgba(12, 20, 45, 0.5) !important;
}
:deep(.el-table__body tr:hover > td) {
  background-color: rgba(0, 240, 255, 0.15) !important;
}
:deep(.el-table) {
  --el-table-bg-color: transparent !important;
  --el-table-text-color: #cfe6ff !important;
  --el-table-header-text-color: #ffffff !important;
  --el-table-row-hover-bg-color: rgba(0, 240, 255, 0.1) !important;
  --el-table-border-color: rgba(0, 240, 255, 0.2) !important;
}

.date-range-info :deep(.el-tag--info) {
  background-color: rgba(0, 240, 255, 0.1) !important;
  border-color: rgba(0, 240, 255, 0.3) !important;
  color: #cfe6ff !important;
  backdrop-filter: blur(2px);
}

:deep(.el-button--link) {
  color: #00f0ff !important;
  text-shadow: 0 0 6px #00f0ff;
  font-weight: 500;
}
:deep(.el-button--link:hover) {
  color: #ffffff !important;
  text-shadow: 0 0 12px #ff00ff;
}
</style>

<!-- 全局流动霓虹边框 -->
<style>
.report-view .neon-border::before {
  content: '';
  position: absolute;
  inset: -2px;
  background: linear-gradient(90deg, #00f0ff, #ff00ff, #00f0ff, #ff00ff);
  background-size: 400% 400%;
  z-index: 0;
  border-radius: 18px;
  animation: adminBorderRotate 3s linear infinite;
  filter: blur(1px);
}
.report-view .neon-border::after {
  content: '';
  position: absolute;
  inset: 2px;
  background: rgba(10, 18, 45, 0.95);
  border-radius: 14px;
  z-index: 1;
}
@keyframes adminBorderRotate {
  0% {
    background-position: 0% 50%;
  }
  50% {
    background-position: 100% 50%;
  }
  100% {
    background-position: 0% 50%;
  }
}
</style>
