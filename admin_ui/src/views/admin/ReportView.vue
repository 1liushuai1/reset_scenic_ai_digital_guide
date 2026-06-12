<template>
  <div class="report-view" ref="scrollContainer">
    <div class="page-header">
      <h2>数据分析报告</h2>
      <p>分析用户交互数据，展示高频话题和情感趋势</p>
    </div>

    <!-- 日期选择 -->
    <el-card class="filter-card">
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

      <el-alert
        v-if="reportData.date_range && !hasData && !loading"
        title="该日期范围内暂无交互数据，请调整筛选条件后重试。"
        type="warning"
        show-icon
        :closable="false"
        style="margin-top: 12px"
      />
    </el-card>

    <!-- 情感趋势 3D 柱状图 -->
      <el-card class="chart-card">
        <template #header>
          <div class="card-header">
            <span>情感趋势分析 (3D柱状图)</span>
            <div class="chart-actions">
              <el-button
                link
                :icon="isEmotionFullscreen ? Close : FullScreen"
                @click="toggleEmotionFullscreen"
              >
                {{ isEmotionFullscreen ? '退出全屏' : '全屏展示' }}
              </el-button>
              <el-button link :icon="Refresh" @click="refreshEmotionChart"> 刷新 </el-button>
            </div>
          </div>
        </template>

        <div class="chart-container" ref="emotionContainerRef">
          <el-button
            v-if="isEmotionFullscreen"
            class="fullscreen-exit-btn"
            circle
            :icon="Close"
            @click="toggleEmotionFullscreen"
          />
          <div ref="emotionChartRef" style="width: 100%; height: 500px"></div>
        </div>

        <div class="chart-description">
          <p>展示不同日期的情感分布情况，x轴为日期，y轴为情感类型，z轴为数量</p>
        </div>
      </el-card>

      <!-- 热门话题 3D 散点图 -->
      <el-card class="chart-card">
        <template #header>
          <div class="card-header">
            <span>热门话题分析 (3D散点图)</span>
            <div class="chart-actions">
              <el-button
                link
                :icon="isTopicFullscreen ? Close : FullScreen"
                @click="toggleTopicFullscreen"
              >
                {{ isTopicFullscreen ? '退出全屏' : '全屏展示' }}
              </el-button>
              <el-button link :icon="Refresh" @click="refreshTopicChart"> 刷新 </el-button>
            </div>
          </div>
        </template>

        <div class="chart-container" ref="topicContainerRef">
          <el-button
            v-if="isTopicFullscreen"
            class="fullscreen-exit-btn"
            circle
            :icon="Close"
            @click="toggleTopicFullscreen"
          />
          <div ref="topicChartRef" style="width: 100%; height: 500px"></div>
        </div>

        <div class="chart-description">
          <p>展示高频话题的分布情况，点的大小表示出现频率，颜色表示话题类别</p>
        </div>
      </el-card>

    <!-- 分析建议 -->
    <el-card class="suggestions-card">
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

    <!-- 数据表格 -->
    <el-card class="data-table-card">
      <template #header>
        <div class="card-header">
          <span>详细数据</span>
          <el-button link :loading="exporting" @click="exportData">
            <el-icon><Download /></el-icon>
            导出数据
          </el-button>
        </div>
      </template>

      <div class="data-row">
        <div class="data-col">
          <h3 class="data-col-title">情感趋势数据</h3>
          <el-table :data="emotionTableData" style="width: 100%" stripe border>
            <el-table-column prop="date" label="日期" width="120" />
            <el-table-column prop="emotion" label="情感类型" width="120" />
            <el-table-column prop="count" label="出现次数" width="100" />
            <el-table-column prop="percentage" label="占比" width="100">
              <template #default="{ row }"> {{ row.percentage }}% </template>
            </el-table-column>
          </el-table>
        </div>

        <div class="data-col">
          <h3 class="data-col-title">热门话题数据</h3>
          <el-table :data="reportData.hot_topics" style="width: 100%" stripe border>
            <el-table-column prop="word" label="关键词" width="150" />
            <el-table-column prop="count" label="出现次数" width="100" />
            <el-table-column label="频率" width="120">
              <template #default="{ row }">
                <el-progress :percentage="calculateTopicPercentage(row.count)" :show-text="false" />
                {{ calculateTopicPercentage(row.count).toFixed(1) }}%
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, nextTick, computed, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, Download, ChatDotRound, FullScreen, Close } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import 'echarts-gl'
import * as XLSX from 'xlsx'
import { getReport } from '@/api/admin'

// 筛选表单
const filterForm = reactive({
  startDate: '',
  endDate: '',
})
const dateFormat = 'YYYY-MM-DD'
const loading = ref(false)
const exporting = ref(false)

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
const emotionContainerRef = ref(null)
const topicContainerRef = ref(null)

let emotionChart = null
let topicChart = null
let resizeHandler = null

// 全屏状态
const isEmotionFullscreen = ref(false)
const isTopicFullscreen = ref(false)

// 标签页
const activeTab = ref('emotion')

// 计算情感表格数据
const emotionTableData = computed(() => {
  const data = []
  if (!reportData.emotion_trend) return data

  // 计算总次数
  let total = 0
  for (const date in reportData.emotion_trend) {
    for (const emotion in reportData.emotion_trend[date]) {
      total += reportData.emotion_trend[date][emotion]
    }
  }

  // 生成表格行
  for (const date in reportData.emotion_trend) {
    for (const emotion in reportData.emotion_trend[date]) {
      const count = reportData.emotion_trend[date][emotion]
      const percentage = total > 0 ? ((count / total) * 100).toFixed(2) : 0
      data.push({
        date,
        emotion,
        count,
        percentage,
      })
    }
  }

  return data
})

// 是否有数据
const hasData = computed(() => {
  const hasTopics = reportData.hot_topics && reportData.hot_topics.length > 0
  const hasEmotion = reportData.emotion_trend && Object.keys(reportData.emotion_trend).length > 0
  return hasTopics || hasEmotion
})

// 计算话题百分比
function calculateTopicPercentage(count) {
  if (!reportData.hot_topics || reportData.hot_topics.length === 0) return 0
  const total = reportData.hot_topics.reduce((sum, topic) => sum + topic.count, 0)
  return total > 0 ? (count / total) * 100 : 0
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
    const response = await getReport({
      startDate: filterForm.startDate,
      endDate: filterForm.endDate,
    })
    Object.assign(reportData, response)
    localStorage.setItem(
      'report_date_range',
      JSON.stringify({
        start: filterForm.startDate,
        end: filterForm.endDate,
      }),
    )
    ElMessage.success('报告生成成功')

    // 渲染图表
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
  localStorage.setItem(
    'report_date_range',
    JSON.stringify({
      start: filterForm.startDate,
      end: filterForm.endDate,
    }),
  )

  fetchReportData()
}

// 格式化日期
function formatDate(date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

// 渲染情感趋势3D柱状图
function renderEmotionChart() {
  if (!emotionChartRef.value) return

  if (emotionChart) {
    emotionChart.dispose()
  }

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
      if (value > 0) {
        seriesData.push([dateIndex, emotionIndex, value])
      }
    })
  })

  const option = {
    tooltip: {
      formatter: function (params) {
        const date = dates[params.value[0]]
        const emotion = emotionList[params.value[1]]
        const value = params.value[2]
        return `${date}<br/>${emotion}: ${value}次`
      },
    },
    visualMap: {
      max: seriesData.length ? Math.max(...seriesData.map((item) => item[2])) : 0,
      inRange: {
        color: ['#5470c6', '#91cc75', '#fac858', '#ee6666', '#73c0de'],
      },
    },
    xAxis3D: {
      type: 'category',
      data: dates,
      name: '日期',
      axisLabel: {
        interval: 0,
        rotate: 45,
      },
    },
    yAxis3D: {
      type: 'category',
      data: emotionList,
      name: '情感类型',
    },
    zAxis3D: {
      type: 'value',
      name: '数量',
    },
    grid3D: {
      boxWidth: 200,
      boxDepth: 80,
      viewControl: {
        distance: 300,
        zoomSensitivity: 1, // 开启滚轮缩放
        rotateSensitivity: 1,
        panSensitivity: 0,
      },
      light: {
        main: { intensity: 1.2 },
        ambient: { intensity: 0.3 },
      },
    },
    series: [
      {
        type: 'bar3D',
        data: seriesData,
        shading: 'lambert',
        label: { show: false },
        emphasis: { label: { show: true } },
      },
    ],
  }

  emotionChart.setOption(option)
}

// 渲染热门话题3D散点图
function renderTopicChart() {
  if (!topicChartRef.value) return

  if (topicChart) {
    topicChart.dispose()
  }

  topicChart = echarts.init(topicChartRef.value)

  const topics = reportData.hot_topics || []
  if (topics.length === 0) {
    topicChart.setOption({
      title: { text: '暂无数据', left: 'center', top: 'center' },
    })
    return
  }

  const data = topics.map((topic, index) => ({
    name: topic.word,
    value: [
      topic.count,
      Math.round((topic.sentiment_score ?? 0) * 50 + 50),
      index * 5,
      topic.count,
      index,
    ],
    count: topic.count,
    sentiment_score: topic.sentiment_score ?? 0,
  }))

  const option = {
    tooltip: {
      formatter: function (params) {
        const s = params.data.sentiment_score
        const sentimentText = s > 0.1 ? '正面' : s < -0.1 ? '负面' : '中性'
        return `${params.data.name}<br/>词频: ${params.data.count}<br/>情感: ${sentimentText} (${(s >= 0 ? '+' : '') + s.toFixed(2)})`
      },
    },
    visualMap: {
      show: false,
      dimension: 4,
      min: 0,
      max: data.length - 1,
      inRange: {
        color: ['#5470c6', '#91cc75', '#fac858', '#ee6666', '#73c0de'],
      },
    },
    xAxis3D: { type: 'value', name: '词频' },
    yAxis3D: { type: 'value', name: '情感倾向' },
    zAxis3D: { type: 'value', name: '排名' },
    grid3D: {
      viewControl: {
        distance: 300,
        zoomSensitivity: 1, // 开启滚轮缩放
        rotateSensitivity: 1,
        panSensitivity: 0,
      },
    },
    series: [
      {
        type: 'scatter3D',
        data: data,
        symbolSize: function (val) {
          return Math.sqrt(val[3]) * 5
        },
        itemStyle: { opacity: 0.8 },
        emphasis: { itemStyle: { color: '#ff0000' } },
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

// 情感图表全屏
async function toggleEmotionFullscreen() {
  const container = emotionContainerRef.value
  if (!container) return

  if (!document.fullscreenElement) {
    await container.requestFullscreen?.()
    isEmotionFullscreen.value = true
  } else {
    await document.exitFullscreen?.()
    isEmotionFullscreen.value = false
  }
}

// 话题图表全屏
async function toggleTopicFullscreen() {
  const container = topicContainerRef.value
  if (!container) return

  if (!document.fullscreenElement) {
    await container.requestFullscreen?.()
    isTopicFullscreen.value = true
  } else {
    await document.exitFullscreen?.()
    isTopicFullscreen.value = false
  }
}

// 监听全屏变化
function handleFullscreenChange() {
  isEmotionFullscreen.value = !!(document.fullscreenElement === emotionContainerRef.value)
  isTopicFullscreen.value = !!(document.fullscreenElement === topicContainerRef.value)

  nextTick(() => {
    if (emotionChart) emotionChart.resize()
    if (topicChart) topicChart.resize()
  })
}

// 导出数据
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
    const emotionSheet =
      emotionRows.length > 0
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
    const topicSheet =
      topicRows.length > 0
        ? XLSX.utils.json_to_sheet(topicRows)
        : XLSX.utils.aoa_to_sheet([['关键词', '出现次数', '频率(%)'], ['（无数据）']])
    XLSX.utils.book_append_sheet(wb, topicSheet, '热门话题')

    // 文件名
    const now = new Date()
    const stamp = [
      now.getFullYear(),
      String(now.getMonth() + 1).padStart(2, '0'),
      String(now.getDate()).padStart(2, '0'),
    ].join('')
    const filename = `数据分析报告_${stamp}.xlsx`

    XLSX.writeFile(wb, filename)
    ElMessage.success('导出成功')
  } catch (e) {
    ElMessage.error(`导出失败: ${e.message || '未知错误'}`)
  } finally {
    exporting.value = false
  }
}

// 窗口大小变化处理
function handleResize() {
  if (emotionChart) emotionChart.resize()
  if (topicChart) topicChart.resize()
}

// 初始化
onMounted(() => {
  resetFilter()
  resizeHandler = handleResize
  window.addEventListener('resize', resizeHandler)
  document.addEventListener('fullscreenchange', handleFullscreenChange)
})

// 组件卸载前清理
onUnmounted(() => {
  if (emotionChart) {
    emotionChart.dispose()
    emotionChart = null
  }
  if (topicChart) {
    topicChart.dispose()
    topicChart = null
  }
  if (resizeHandler) {
    window.removeEventListener('resize', resizeHandler)
  }
  document.removeEventListener('fullscreenchange', handleFullscreenChange)
})
</script>

<style scoped>
.report-view {
  min-height: calc(100vh - 60px);
  padding: 20px;
  box-sizing: border-box;
}

.page-header {
  margin-bottom: 20px;
}

.page-header h2 {
  margin: 0 0 8px 0;
  color: #303133;
}

.page-header p {
  margin: 0;
  color: #606266;
}

.filter-card {
  margin-bottom: 20px;
}

.filter-form {
  margin-bottom: 15px;
}

.date-range-info {
  margin-top: 10px;
}

.chart-card {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.chart-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.chart-container {
  margin: 20px 0;
  position: relative;
}

/* 全屏悬浮退出按钮 */
.fullscreen-exit-btn {
  position: absolute;
  top: 20px;
  right: 20px;
  z-index: 9999;
  background-color: rgba(0, 0, 0, 0.5);
  color: white;
  border: none;
}
.fullscreen-exit-btn:hover {
  background-color: rgba(0, 0, 0, 0.7);
}

/* 全屏样式 */
.chart-container:fullscreen {
  background-color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
}
.chart-container:fullscreen > div {
  height: 90vh !important;
  width: 95vw !important;
}

.chart-description {
  margin-top: 15px;
  color: #909399;
  font-size: 14px;
}

.suggestions-card {
  margin-bottom: 20px;
}

.suggestions-content {
  padding: 10px 0;
}

.suggestion-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.suggestion-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px;
  background-color: #f8f9fa;
  border-radius: 6px;
}

.suggestion-icon {
  color: #409eff;
  margin-top: 2px;
}

.data-table-card {
  margin-bottom: 20px;
}

.data-row {
  display: flex;
  gap: 24px;
}
.data-col {
  flex: 1;
  min-width: 0;
}
.data-col-title {
  margin: 0 0 12px 0;
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}
</style>
