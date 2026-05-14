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
    </el-card>

    <!-- 情感趋势 3D 柱状图（添加 wheel 事件接管） -->
    <el-card class="chart-card">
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

    <!-- 热门话题 3D 散点图（添加 wheel 事件接管） -->
    <el-card class="chart-card">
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
          <el-button link @click="exportData">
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
                <el-progress :percentage="calculateTopicPercentage(row.count)" :show-text="false" />
                {{ calculateTopicPercentage(row.count).toFixed(1) }}%
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, nextTick, computed, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, Download, ChatDotRound } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import 'echarts-gl'
import { getReport } from '@/api/admin'

// 筛选表单
const filterForm = reactive({
  startDate: '',
  endDate: '',
})
const dateFormat = 'YYYY-MM-DD'
const loading = ref(false)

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
const scrollContainer = ref(null) // 滚动容器引用
let emotionChart = null
let topicChart = null

// 标签页
const activeTab = ref('emotion')

// 手动滚动容器（用于图表区域）
function handleChartWheel(event) {
  if (!scrollContainer.value) return
  const delta = event.deltaY
  scrollContainer.value.scrollTop += delta
  // @wheel.prevent 已阻止默认行为，无需额外代码
}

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
    const response = await getReport(filterForm.startDate, filterForm.endDate)
    Object.assign(reportData, response)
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

  fetchReportData()
}

// 格式化日期
function formatDate(date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

// 渲染情感趋势3D柱状图（禁用滚轮缩放）
function renderEmotionChart() {
  if (!emotionChartRef.value) return

  // 销毁旧图表
  if (emotionChart) {
    emotionChart.dispose()
  }

  emotionChart = echarts.init(emotionChartRef.value)

  // 准备数据
  const dates = Object.keys(reportData.emotion_trend || {}).sort()
  const emotions = new Set()
  const seriesData = []

  // 收集所有情感类型
  dates.forEach((date) => {
    const dayData = reportData.emotion_trend[date] || {}
    Object.keys(dayData).forEach((emotion) => emotions.add(emotion))
  })

  const emotionList = Array.from(emotions)

  // 生成系列数据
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
        zoomSensitivity: 0, // 禁用滚轮缩放
        rotateSensitivity: 1,
        panSensitivity: 0,
      },
      light: {
        main: {
          intensity: 1.2,
        },
        ambient: {
          intensity: 0.3,
        },
      },
    },
    series: [
      {
        type: 'bar3D',
        data: seriesData,
        shading: 'lambert',
        label: {
          show: false,
        },
        emphasis: {
          label: {
            show: true,
          },
        },
      },
    ],
  }

  emotionChart.setOption(option)
}

// 渲染热门话题3D散点图（禁用滚轮缩放）
function renderTopicChart() {
  if (!topicChartRef.value) return

  // 销毁旧图表
  if (topicChart) {
    topicChart.dispose()
  }

  topicChart = echarts.init(topicChartRef.value)

  const topics = reportData.hot_topics || []
  if (topics.length === 0) {
    topicChart.setOption({
      title: {
        text: '暂无数据',
        left: 'center',
        top: 'center',
      },
    })
    return
  }

  // 准备数据
  const data = topics.map((topic, index) => ({
    name: topic.word,
    value: [
      Math.random() * 100, // x: 随机分布
      Math.random() * 100, // y: 随机分布
      Math.random() * 100, // z: 随机分布
      topic.count, // 用于点的大小
      index, // 用于颜色
    ],
    count: topic.count,
  }))

  const option = {
    tooltip: {
      formatter: function (params) {
        return `${params.data.name}<br/>出现次数: ${params.data.count}`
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
    xAxis3D: {
      type: 'value',
      name: 'X',
    },
    yAxis3D: {
      type: 'value',
      name: 'Y',
    },
    zAxis3D: {
      type: 'value',
      name: 'Z',
    },
    grid3D: {
      viewControl: {
        distance: 300,
        zoomSensitivity: 0, // 禁用滚轮缩放
        rotateSensitivity: 1,
        panSensitivity: 0,
      },
    },
    series: [
      {
        type: 'scatter3D',
        data: data,
        symbolSize: function (val) {
          return Math.sqrt(val[3]) * 5 // 根据次数调整点的大小
        },
        itemStyle: {
          opacity: 0.8,
        },
        emphasis: {
          itemStyle: {
            color: '#ff0000',
          },
        },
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

// 导出数据
function exportData() {
  ElMessage.info('导出功能需要后端支持，当前为演示模式')
  // 在实际项目中，这里应该调用导出API
}

// 初始化
onMounted(() => {
  // 设置默认日期范围（最近7天）
  resetFilter()

  // 监听窗口大小变化，重绘图表
  window.addEventListener('resize', () => {
    if (emotionChart) emotionChart.resize()
    if (topicChart) topicChart.resize()
  })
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
  window.removeEventListener('resize', () => {})
})
</script>

<style scoped>
/* 关键：让 .report-view 成为滚动容器，高度需根据顶部导航栏调整 */
.report-view {
  height: calc(100vh - 60px); /* 请将 60px 改为您的顶部导航栏实际高度 */
  overflow-y: auto;
  padding: 20px;
  box-sizing: border-box;
}

/* 确保全局 body 不产生额外滚动条 */
:global(html),
:global(body) {
  margin: 0;
  padding: 0;
  height: 100%;
  overflow: hidden;
}

/* 其余样式保持不变 */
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

.chart-container {
  margin: 20px 0;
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
</style>
