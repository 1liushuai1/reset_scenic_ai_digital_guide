<template>
  <div class="dashboard-view" ref="scrollContainer">
    <div class="page-header">
      <h2>管理后台仪表盘</h2>
      <p>实时监控系统运行状态和用户互动情况</p>
    </div>

    <!-- 指标卡片 -->
    <div class="metric-cards">
      <el-card class="metric-card">
        <div class="metric-content">
          <div class="metric-icon" style="background-color: #409eff">
            <el-icon><User /></el-icon>
          </div>
          <div class="metric-info">
            <div class="metric-value">{{ dashboardData.today_visitors || 0 }}</div>
            <div class="metric-label">今日访问人次</div>
          </div>
        </div>
        <div class="metric-footer">
          <span class="metric-trend">
            较昨日 <span :class="getTrendClass(todayVsYesterday)">{{ todayVsYesterday }}</span>
          </span>
        </div>
      </el-card>

      <el-card class="metric-card">
        <div class="metric-content">
          <div class="metric-icon" style="background-color: #67c23a">
            <el-icon><UserFilled /></el-icon>
          </div>
          <div class="metric-info">
            <div class="metric-value">{{ dashboardData.week_visitors || 0 }}</div>
            <div class="metric-label">本周访问人次</div>
          </div>
        </div>
        <div class="metric-footer">
          <span class="metric-trend">
            较上周 <span :class="getTrendClass(weekVsLastWeek)">{{ weekVsLastWeek }}</span>
          </span>
        </div>
      </el-card>

      <el-card class="metric-card">
        <div class="metric-content">
          <div class="metric-icon" style="background-color: #e6a23c">
            <el-icon><ChatDotRound /></el-icon>
          </div>
          <div class="metric-info">
            <div class="metric-value">{{ totalInteractions || 0 }}</div>
            <div class="metric-label">今日互动次数</div>
          </div>
        </div>
        <div class="metric-footer">
          <span class="metric-trend">
            较昨日
            <span :class="getTrendClass(interactionVsYesterday)">{{ interactionVsYesterday }}</span>
          </span>
        </div>
      </el-card>

      <el-card class="metric-card">
        <div class="metric-content">
          <div class="metric-icon" style="background-color: #f56c6c">
            <el-icon><Clock /></el-icon>
          </div>
          <div class="metric-info">
            <div class="metric-value">{{ avgLatency || 0 }}ms</div>
            <div class="metric-label">平均响应延迟</div>
          </div>
        </div>
        <div class="metric-footer">
          <span class="metric-trend">
            较昨日
            <span :class="getTrendClass(latencyVsYesterday, 'latency')">{{
              latencyVsYesterday
            }}</span>
          </span>
        </div>
      </el-card>
    </div>

    <!-- 热门问题表格 -->
    <el-card class="hot-questions-card">
      <template #header>
        <div class="card-header">
          <span>今日热门问题 TOP5</span>
          <el-button link :icon="Refresh" @click="fetchDashboardData"> 刷新 </el-button>
        </div>
      </template>

      <el-table
        v-loading="loading"
        :data="dashboardData.hot_questions"
        style="width: 100%"
        border
        max-height="400"
      >
        <el-table-column prop="question" label="问题内容" min-width="300">
          <template #default="{ row }">
            <div class="question-cell">
              <div class="question-text">{{ row.question }}</div>
              <div class="question-meta">
                <el-tag size="small" type="info"> 出现 {{ row.count }} 次 </el-tag>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-button link @click="viewQuestionDetail(row)"> 查看详情 </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div
        class="empty-state"
        v-if="!dashboardData.hot_questions || dashboardData.hot_questions.length === 0"
      >
        <el-empty description="暂无热门问题数据" />
      </div>
    </el-card>

    <!-- 满意度趋势 3D 折线图 -->
    <el-card class="chart-card">
      <template #header>
        <div class="card-header">
          <span>满意度趋势分析 (3D折线图)</span>
          <div class="chart-actions">
            <el-radio-group v-model="chartType" size="small">
              <el-radio-button label="line">折线图</el-radio-button>
              <el-radio-button label="bar">柱状图</el-radio-button>
            </el-radio-group>
            <el-button link :icon="isFullscreen ? Close : FullScreen" @click="toggleFullscreen">
              {{ isFullscreen ? '退出全屏' : '全屏展示' }}
            </el-button>
            <el-button link :icon="Refresh" @click="refreshChart"> 刷新 </el-button>
          </div>
        </div>
      </template>

      <div class="chart-container" ref="chartContainerRef">
        <el-button
          v-if="isFullscreen"
          class="fullscreen-exit-btn"
          circle
          :icon="Close"
          @click="toggleFullscreen"
        />
        <div ref="satisfactionChartRef" style="width: 100%; height: 500px"></div>
      </div>

      <div class="chart-description">
        <p>展示满意度趋势，x轴为日期，y轴为平均响应延迟（越低越好），z轴为服务人次</p>
      </div>
    </el-card>

    <!-- 数据概览 -->
    <el-card class="overview-card">
      <template #header>
        <div class="card-header">
          <span>数据概览</span>
        </div>
      </template>

      <div class="overview-content">
        <div class="overview-item">
          <div class="overview-label">数据更新时间</div>
          <div class="overview-value">{{ lastUpdateTime }}</div>
        </div>
        <div class="overview-item">
          <div class="overview-label">平均会话时长</div>
          <div class="overview-value">{{ avgSessionDuration || '--' }}</div>
        </div>
        <div class="overview-item">
          <div class="overview-label">用户满意度</div>
          <div class="overview-value">{{ satisfactionRate || '--' }}</div>
        </div>
        <div class="overview-item">
          <div class="overview-label">系统可用性</div>
          <div class="overview-value">{{ systemAvailability || '--' }}</div>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, nextTick, computed, watch, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import {
  User,
  UserFilled,
  ChatDotRound,
  Clock,
  Refresh,
  FullScreen,
  Close,
} from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import 'echarts-gl'
import { getDashboard } from '@/api/admin'

// 仪表盘数据
const dashboardData = reactive({
  today_visitors: 0,
  yesterday_visitors: 0,
  week_visitors: 0,
  last_week_visitors: 0,
  today_interaction_count: 0,
  yesterday_interaction_count: 0,
  today_avg_latency: null,
  yesterday_avg_latency: null,
  hot_questions: [],
  satisfaction_trend: [],
})

const loading = ref(false)
const chartType = ref('line')

// 图表引用 & 滚动容器
const satisfactionChartRef = ref(null)
const chartContainerRef = ref(null)
const scrollContainer = ref(null)
let satisfactionChart = null

// 全屏状态
const isFullscreen = ref(false)

// 计算属性
const totalInteractions = computed(() => {
  return dashboardData.today_interaction_count || 0
})

const avgLatency = computed(() => {
  if (dashboardData.today_avg_latency === null || dashboardData.today_avg_latency === undefined)
    return '--'
  return dashboardData.today_avg_latency.toFixed(2)
})

// 环比趋势
const todayVsYesterday = ref('—')
const weekVsLastWeek = ref('—')
const interactionVsYesterday = ref('—')
const latencyVsYesterday = ref('—')

const lastUpdateTime = ref('--')
const avgSessionDuration = ref('--')
const satisfactionRate = ref('--')
const systemAvailability = ref('--')

// 获取趋势样式
function getTrendClass(trend, type) {
  const isUp = trend.startsWith('+')
  const isDown = trend.startsWith('-')
  if (!isUp && !isDown) return 'trend-neutral'
  if (type === 'latency') {
    return isDown ? 'trend-up' : 'trend-down'
  }
  return isUp ? 'trend-up' : 'trend-down'
}

// 计算环比百分比
function calcChange(current, previous) {
  if (current === null || current === undefined) return '—'
  if (previous === null || previous === undefined || previous === 0) return '—'
  const pct = ((current - previous) / previous) * 100
  const sign = pct > 0 ? '+' : ''
  return sign + pct.toFixed(1) + '%'
}

// 获取仪表盘数据
async function fetchDashboardData() {
  loading.value = true
  try {
    const response = await getDashboard()
    Object.assign(dashboardData, response)

    // 实时计算环比
    todayVsYesterday.value = calcChange(
      dashboardData.today_visitors,
      dashboardData.yesterday_visitors,
    )
    weekVsLastWeek.value = calcChange(dashboardData.week_visitors, dashboardData.last_week_visitors)
    interactionVsYesterday.value = calcChange(
      dashboardData.today_interaction_count,
      dashboardData.yesterday_interaction_count,
    )
    latencyVsYesterday.value = calcChange(
      dashboardData.today_avg_latency,
      dashboardData.yesterday_avg_latency,
    )

    // 更新元数据
    lastUpdateTime.value = new Date().toLocaleString('zh-CN')
    avgSessionDuration.value = '5分30秒'
    satisfactionRate.value = '92%'
    systemAvailability.value = '99.8%'

    ElMessage.success('数据更新成功')

    nextTick(() => {
      renderSatisfactionChart()
    })
  } catch (error) {
    ElMessage.error(`获取数据失败: ${error.message || '未知错误'}`)
  } finally {
    loading.value = false
  }
}

// 渲染满意度趋势3D折线图 —— 已恢复默认正常配色
function renderSatisfactionChart() {
  if (!satisfactionChartRef.value) return

  if (satisfactionChart) {
    satisfactionChart.dispose()
  }

  satisfactionChart = echarts.init(satisfactionChartRef.value)

  const trendData = dashboardData.satisfaction_trend || []
  if (trendData.length === 0) {
    satisfactionChart.setOption({
      backgroundColor: 'transparent',
      title: {
        text: '暂无数据',
        left: 'center',
        top: 'center',
        textStyle: { color: '#fff' },
      },
    })
    return
  }

  const dates = trendData.map((item) => item.date)
  const latencies = trendData.map((item) => item.avg_latency)
  const interactions = trendData.map((item) => item.interaction_count)
  const lineData = trendData.map((item, index) => [index, item.avg_latency, item.interaction_count])

  const option = {
    backgroundColor: 'transparent',
    tooltip: {
      backgroundColor: 'rgba(20,25,35,0.95)',
      borderColor: '#409eff',
      borderWidth: 1,
      textStyle: { color: '#fff' },
      formatter: (params) => {
        const data = params.data
        const index = data[0]
        return `${dates[index]}<br/>平均延迟: ${data[1]}ms<br/>互动次数: ${data[2]}次`
      },
    },
    visualMap: {
      show: false,
      dimension: 2,
      min: Math.min(...interactions),
      max: Math.max(...interactions),
      inRange: { color: ['#5470c6', '#91cc75', '#fac858', '#ee6666', '#73c0de'] },
    },
    xAxis3D: {
      type: 'category',
      data: dates,
      name: '日期',
      axisLabel: { interval: 0, rotate: 45, color: '#eef5ff' },
      axisLine: { lineStyle: { color: '#ccc', width: 1 } },
      splitLine: { lineStyle: { color: '#444' } },
      nameTextStyle: { color: '#fff' },
    },
    yAxis3D: {
      type: 'value',
      name: '平均延迟 (ms)',
      axisLabel: { color: '#eef5ff' },
      axisLine: { lineStyle: { color: '#ccc', width: 1 } },
      splitLine: { lineStyle: { color: '#444' } },
      nameTextStyle: { color: '#fff' },
    },
    zAxis3D: {
      type: 'value',
      name: '互动次数',
      axisLabel: { color: '#eef5ff' },
      axisLine: { lineStyle: { color: '#ccc', width: 1 } },
      splitLine: { lineStyle: { color: '#444' } },
      nameTextStyle: { color: '#fff' },
    },
    grid3D: {
      boxWidth: 200,
      boxDepth: 80,
      viewControl: {
        distance: 300,
        rotateSensitivity: 1,
        zoomSensitivity: 1, // 开启滚轮缩放
      },
      light: { main: { intensity: 1.2 }, ambient: { intensity: 0.4 } },
      axisPointer: { lineStyle: { color: '#666' } },
    },
    series: [
      {
        type: chartType.value === 'line' ? 'line3D' : 'bar3D',
        data: lineData,
        lineStyle: { width: 4, color: '#5470c6' },
        itemStyle: { color: '#5470c6' },
        emphasis: {
          lineStyle: { width: 6, color: '#ee6666' },
          itemStyle: { color: '#ee6666' },
        },
      },
    ],
  }

  satisfactionChart.setOption(option)
}

// 全屏切换
async function toggleFullscreen() {
  const container = chartContainerRef.value
  if (!container) return

  if (!document.fullscreenElement) {
    await container.requestFullscreen?.()
    isFullscreen.value = true
  } else {
    await document.exitFullscreen?.()
    isFullscreen.value = false
  }
}

// 监听全屏变化
function handleFullscreenChange() {
  isFullscreen.value = !!(document.fullscreenElement === chartContainerRef.value)
  nextTick(() => {
    if (satisfactionChart) satisfactionChart.resize()
  })
}

function refreshChart() {
  renderSatisfactionChart()
}

function viewQuestionDetail(row) {
  ElMessage.info(`查看问题详情: ${row.question}`)
}

const handleResize = () => {
  if (satisfactionChart) satisfactionChart.resize()
}

onMounted(() => {
  fetchDashboardData()
  window.addEventListener('resize', handleResize)
  document.addEventListener('fullscreenchange', handleFullscreenChange)
})

watch(chartType, renderSatisfactionChart)

onUnmounted(() => {
  if (satisfactionChart) {
    satisfactionChart.dispose()
    satisfactionChart = null
  }
  window.removeEventListener('resize', handleResize)
  document.removeEventListener('fullscreenchange', handleFullscreenChange)
})
</script>

<style scoped>
/* 核心滚动修复 + 深色背景 */
.dashboard-view {
  /* 核心修复：改为 min-height，去掉内部滚动 */
  min-height: calc(100vh - 60px);
  padding: 20px;
  box-sizing: border-box;
  background: #1e1e1e;
  color: #ffffff;
}

.page-header {
  margin-bottom: 20px;
}

.page-header h2 {
  margin: 0 0 8px 0;
  color: #fff;
}

.page-header p {
  margin: 0;
  color: #aaa;
}

/* 卡片统一样式 */
:deep(.el-card) {
  background: #252525 !important;
  border: none !important;
  border-radius: 8px;
}

:deep(.el-card__header) {
  background: transparent !important;
  border-bottom: 1px solid #333 !important;
  color: #fff !important;
}

.metric-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 20px;
  margin-bottom: 20px;
}

.metric-card {
  border-radius: 8px;
}

.metric-content {
  display: flex;
  align-items: center;
  gap: 16px;
}

.metric-icon {
  width: 48px;
  height: 48px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  font-size: 24px;
}

.metric-info {
  flex: 1;
}

.metric-value {
  font-size: 28px;
  font-weight: bold;
  color: #fff;
  margin-bottom: 4px;
}

.metric-label {
  font-size: 14px;
  color: #ccc;
}

.metric-footer {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid #333;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.metric-trend {
  font-size: 12px;
  color: #ccc;
}

.trend-up {
  color: #67c23a;
}

.trend-down {
  color: #f56c6c;
}

.trend-neutral {
  color: #909399;
}

.hot-questions-card {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  color: #fff;
}

.question-cell {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.question-text {
  line-height: 1.5;
  color: #fff;
}

.question-meta {
  display: flex;
  align-items: center;
  gap: 8px;
}

.empty-state {
  padding: 40px 0;
  background: #252525;
}

:deep(.el-empty) {
  --el-empty-fill-color: #444;
  --el-empty-text-color: #aaa;
}

.chart-card {
  margin-bottom: 20px;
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

/* 全屏样式适配暗黑 */
.chart-container:fullscreen {
  background-color: #1e1e1e !important;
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
  color: #aaa;
  font-size: 14px;
}

.overview-card {
  margin-bottom: 20px;
}

.overview-content {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 20px;
}

.overview-item {
  padding: 16px;
  background-color: #2b2b2b;
  border-radius: 6px;
}

.overview-label {
  font-size: 14px;
  color: #ccc;
  margin-bottom: 8px;
}

.overview-value {
  font-size: 20px;
  font-weight: bold;
  color: #fff;
}

/* 表格深色样式 */
:deep(.el-table) {
  background-color: #252525 !important;
  color: #ffffff !important;
}
:deep(.el-table th) {
  background-color: #2b2b2b !important;
  color: #ffffff !important;
  border-color: #333 !important;
}
:deep(.el-table td) {
  background-color: #252525 !important;
  color: #ffffff !important;
  border-color: #333 !important;
}
:deep(.el-table__row:hover > td) {
  background-color: #333 !important;
}

/* 按钮与组件颜色 */
:deep(.el-button--default) {
  background: #333 !important;
  border-color: #444 !important;
  color: #fff !important;
}
:deep(.el-radio-button__inner) {
  background: #333 !important;
  border-color: #444 !important;
  color: #fff !important;
}
:deep(.el-radio-button.is-active .el-radio-button__inner) {
  background: #409eff !important;
  border-color: #409eff !important;
}
:deep(.el-button--link) {
  color: #409eff !important;
}

@media (max-width: 768px) {
  .metric-cards {
    grid-template-columns: 1fr;
  }
  .overview-content {
    grid-template-columns: 1fr;
  }
}
</style>
