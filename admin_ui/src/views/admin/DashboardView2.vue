<template>
  <div class="dashboard-view" ref="scrollContainer">
    <div class="page-header">
      <h2>管理后台仪表盘</h2>
      <p>实时监控系统运行状态和用户互动情况 · 数据驱动决策</p>
    </div>

    <!-- 指标卡片（增加环比趋势图标和动画） -->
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
            <el-icon :class="getTrendIcon(todayVsYesterday)" />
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
            <el-icon :class="getTrendIcon(weekVsLastWeek)" />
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
            <el-icon :class="getTrendIcon(interactionVsYesterday)" />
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
            <el-icon :class="getTrendIcon(latencyVsYesterday, 'latency')" />
            较昨日
            <span :class="getTrendClass(latencyVsYesterday, 'latency')">{{
              latencyVsYesterday
            }}</span>
          </span>
        </div>
      </el-card>
    </div>

    <!-- 新增：数据分布与对比模块 -->
    <div class="chart-row">
      <!-- 新增：互动时段分布柱状图 -->
      <el-card class="chart-card half-width">
        <template #header>
          <div class="card-header">
            <span>用户互动时段分布</span>
            <el-button link :icon="Refresh" @click="renderHourlyChart"> 刷新 </el-button>
          </div>
        </template>
        <div ref="hourlyChartRef" class="mini-chart-container"></div>
      </el-card>

      <!-- 新增：延迟分布饼图 -->
      <el-card class="chart-card half-width">
        <template #header>
          <div class="card-header">
            <span>响应延迟分布占比</span>
            <el-button link :icon="Refresh" @click="renderLatencyPieChart"> 刷新 </el-button>
          </div>
        </template>
        <div ref="latencyPieChartRef" class="mini-chart-container"></div>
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
        stripe
        max-height="400"
      >
        <el-table-column prop="question" label="问题内容" min-width="300">
          <template #default="{ row }">
            <div class="question-cell">
              <div class="question-text">{{ row.question }}</div>
              <div class="question-meta">
                <el-tag size="small" type="info"> 出现 {{ row.count }} 次 </el-tag>
                <el-progress
                  :percentage="getQuestionPercent(row.count)"
                  :stroke-width="6"
                  :width="80"
                />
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

    <!-- 满意度趋势 3D 折线图（优化了视觉效果和交互） -->
    <el-card class="chart-card">
      <template #header>
        <div class="card-header">
          <span>满意度趋势分析 (3D折线图)</span>
          <div class="chart-actions">
            <el-radio-group v-model="chartType" size="small">
              <el-radio-button label="line">折线图</el-radio-button>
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
        <p>
          展示多维度趋势分析：x轴为日期，y轴为平均响应延迟（越低越好），z轴为服务人次。颜色深度表示互动热度，支持拖拽旋转查看数据。
        </p>
      </div>
    </el-card>

    <!-- 数据概览（增加了指标进度条和风险提示） -->
    <el-card class="overview-card">
      <template #header>
        <div class="card-header">
          <span>系统健康度概览</span>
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
          <el-progress :percentage="parseInt(satisfactionRate)" :status="getSatisfactionStatus" />
        </div>
        <div class="overview-item">
          <div class="overview-label">系统可用性</div>
          <div class="overview-value">{{ systemAvailability || '--' }}</div>
          <el-progress :percentage="parseInt(systemAvailability)" :status="getAvailabilityStatus" />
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
  ArrowUp,
  ArrowDown,
  Minus,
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
  hourly_interactions: [],
  latency_distribution: [],
})

const loading = ref(false)
const chartType = ref('line')

// 图表引用
const satisfactionChartRef = ref(null)
const hourlyChartRef = ref(null)
const latencyPieChartRef = ref(null)
const scrollContainer = ref(null)
const chartContainerRef = ref(null)
let satisfactionChart = null
let hourlyChart = null
let latencyPieChart = null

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

// 获取趋势图标
function getTrendIcon(trend, type) {
  const isUp = trend.startsWith('+')
  const isDown = trend.startsWith('-')
  if (!isUp && !isDown) return Minus
  if (type === 'latency') {
    return isDown ? ArrowUp : ArrowDown
  }
  return isUp ? ArrowUp : ArrowDown
}

// 计算环比百分比
function calcChange(current, previous) {
  if (current === null || current === undefined) return '—'
  if (previous === null || previous === undefined || previous === 0) return '—'
  const pct = ((current - previous) / previous) * 100
  const sign = pct > 0 ? '+' : ''
  return sign + pct.toFixed(1) + '%'
}

// 热门问题占比计算
function getQuestionPercent(count) {
  const maxCount = Math.max(...dashboardData.hot_questions.map((q) => q.count))
  return Math.round((count / maxCount) * 100)
}

// 健康度状态
const getSatisfactionStatus = computed(() => {
  const rate = parseInt(satisfactionRate.value)
  if (rate >= 90) return 'success'
  if (rate >= 70) return 'warning'
  return 'exception'
})

const getAvailabilityStatus = computed(() => {
  const rate = parseInt(systemAvailability.value)
  if (rate >= 99.9) return 'success'
  if (rate >= 99) return 'warning'
  return 'exception'
})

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

    // 更新元数据（基于真实API数据）
    lastUpdateTime.value = new Date().toLocaleString('zh-CN')

    // 满意度 — 基于真实 emotion_label
    if (dashboardData.satisfaction_rate != null) {
      satisfactionRate.value = `${dashboardData.satisfaction_rate}%`
    } else {
      satisfactionRate.value = '--'
    }

    // 系统可用率 — 基于真实交互成功率
    if (dashboardData.system_availability != null) {
      systemAvailability.value = `${dashboardData.system_availability}%`
    } else {
      systemAvailability.value = '--'
    }

    // 平均响应时间 — 基于真实 latency_ms
    if (dashboardData.avg_latency_seconds != null) {
      const sec = dashboardData.avg_latency_seconds
      avgSessionDuration.value = sec >= 60
        ? `${Math.floor(sec / 60)}分${Math.round(sec % 60)}秒`
        : `${sec}秒`
    } else {
      avgSessionDuration.value = '--'
    }

    ElMessage.success('数据更新成功')

    nextTick(() => {
      renderSatisfactionChart()
      renderHourlyChart()
      renderLatencyPieChart()
    })
  } catch (error) {
    ElMessage.error(`获取数据失败: ${error.message || '未知错误'}`)
  } finally {
    loading.value = false
  }
}

// 渲染满意度趋势3D折线图（优化版）
function renderSatisfactionChart() {
  if (!satisfactionChartRef.value) return

  if (satisfactionChart) {
    satisfactionChart.dispose()
  }

  satisfactionChart = echarts.init(satisfactionChartRef.value)

  const trendData = dashboardData.satisfaction_trend || []
  if (trendData.length === 0) {
    satisfactionChart.setOption({
      title: { text: '暂无数据', left: 'center', top: 'center' },
    })
    return
  }

  const dates = trendData.map((item) => item.date)
  const positive = trendData.map((item) => item.positive)
  const neutral = trendData.map((item) => item.neutral)
  const negative = trendData.map((item) => item.negative)
  const rate = trendData.map((item) => item.satisfaction_rate)

  const option = {
    backgroundColor: 'transparent',
    animationDuration: 800,
    animationEasing: 'cubicOut',
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      backgroundColor: '#2b2b2b',
      borderColor: '#444',
      textStyle: { color: '#fff' },
      formatter: (params) => {
        const date = params[0].axisValue
        let html = `<strong>${date}</strong><br/>`
        params.forEach((p) => {
          html += `${p.marker} ${p.seriesName}: ${p.value}${p.seriesName === '满意度' ? '%' : '次'}<br/>`
        })
        return html
      },
    },
    legend: {
      data: ['正面情绪', '中性情绪', '负面情绪', '满意度'],
      top: 0,
      textStyle: { color: '#fff' },
    },
    grid: { left: '3%', right: '4%', top: '15%', bottom: '10%', containLabel: true },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: { color: '#fff', rotate: 45 },
    },
    yAxis: [
      {
        type: 'value',
        name: '次数',
        axisLabel: { color: '#fff' },
        splitLine: { lineStyle: { color: '#333' } },
      },
      {
        type: 'value',
        name: '满意度 (%)',
        min: 0,
        max: 100,
        axisLabel: { color: '#fff', formatter: '{value}%' },
      },
    ],
    series: [
      {
        name: '正面情绪',
        type: 'bar',
        stack: 'emotion',
        data: positive,
        itemStyle: { color: '#67c23a' },
        emphasis: { itemStyle: { color: '#67c23a' } },
      },
      {
        name: '中性情绪',
        type: 'bar',
        stack: 'emotion',
        data: neutral,
        itemStyle: { color: '#e6a23c' },
        emphasis: { itemStyle: { color: '#e6a23c' } },
      },
      {
        name: '负面情绪',
        type: 'bar',
        stack: 'emotion',
        data: negative,
        itemStyle: { color: '#f56c6c' },
        emphasis: { itemStyle: { color: '#f56c6c' } },
      },
      {
        name: '满意度',
        type: 'line',
        yAxisIndex: 1,
        data: rate,
        smooth: true,
        lineStyle: { width: 3, color: '#409eff' },
        itemStyle: { color: '#409eff' },
        markLine: {
          silent: true,
          data: [{ yAxis: 90, label: { formatter: '优秀线 90%' }, lineStyle: { color: '#67c23a' } }],
        },
      },
    ],
  }

  satisfactionChart.setOption(option)
}

// 新增：渲染时段分布柱状图
function renderHourlyChart() {
  if (!hourlyChartRef.value) return

  if (hourlyChart) hourlyChart.dispose()
  hourlyChart = echarts.init(hourlyChartRef.value)

  const data = dashboardData.hourly_interactions || []
  const option = {
    backgroundColor: 'transparent',
    animationDuration: 800,
    animationEasing: 'cubicOut',
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#2b2b2b',
      borderColor: '#444',
      textStyle: { color: '#fff' },
    },
    grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
    xAxis: {
      type: 'category',
      data: data.map((d) => d.hour),
      axisLabel: { color: '#fff' },
      axisLine: { lineStyle: { color: '#666' } },
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: '#fff' },
      axisLine: { lineStyle: { color: '#666' } },
    },
    series: [
      {
        name: '互动次数',
        type: 'bar',
        data: data.map((d) => d.count),
        itemStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: '#409eff' },
            { offset: 1, color: '#73c0de' },
          ]),
        },
        emphasis: {
          itemStyle: { color: '#ee6666' },
        },
      },
    ],
  }
  hourlyChart.setOption(option)
}

// 新增：渲染延迟分布饼图
function renderLatencyPieChart() {
  if (!latencyPieChartRef.value) return

  if (latencyPieChart) latencyPieChart.dispose()
  latencyPieChart = echarts.init(latencyPieChartRef.value)

  const data = dashboardData.latency_distribution || []
  const option = {
    backgroundColor: 'transparent',
    animationDuration: 800,
    animationEasing: 'cubicOut',
    tooltip: {
      trigger: 'item',
      backgroundColor: '#2b2b2b',
      borderColor: '#444',
      textStyle: { color: '#fff' },
    },
    legend: { orient: 'vertical', left: 'left', textStyle: { color: '#fff' } },
    series: [
      {
        name: '延迟分布',
        type: 'pie',
        radius: ['40%', '70%'],
        avoidLabelOverlap: false,
        itemStyle: { borderRadius: 10, borderColor: '#333', borderWidth: 2 },
        label: { show: false, color: '#fff' },
        emphasis: {
          label: { show: true, fontSize: 16, fontWeight: 'bold', color: '#fff' },
        },
        labelLine: { show: false },
        data: data,
        color: ['#67c23a', '#e6a23c', '#f56c6c'],
      },
    ],
  }
  latencyPieChart.setOption(option)
}

function refreshChart() {
  renderSatisfactionChart()
  renderHourlyChart()
  renderLatencyPieChart()
}

function viewQuestionDetail(row) {
  ElMessage.info(`查看问题详情: ${row.question}`)
}

// 全屏切换逻辑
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
  isFullscreen.value = !!document.fullscreenElement
  nextTick(() => {
    if (satisfactionChart) satisfactionChart.resize()
  })
}

const handleResize = () => {
  if (satisfactionChart) satisfactionChart.resize()
  if (hourlyChart) hourlyChart.resize()
  if (latencyPieChart) latencyPieChart.resize()
}

let pollingTimer = null

onMounted(() => {
  fetchDashboardData()
  pollingTimer = setInterval(fetchDashboardData, 30000)
  window.addEventListener('resize', handleResize)
  document.addEventListener('fullscreenchange', handleFullscreenChange)
})

watch(chartType, renderSatisfactionChart)

onUnmounted(() => {
  clearInterval(pollingTimer)
  pollingTimer = null
  if (satisfactionChart) {
    satisfactionChart.dispose()
    satisfactionChart = null
  }
  if (hourlyChart) {
    hourlyChart.dispose()
    hourlyChart = null
  }
  if (latencyPieChart) {
    latencyPieChart.dispose()
    latencyPieChart = null
  }
  window.removeEventListener('resize', handleResize)
  document.removeEventListener('fullscreenchange', handleFullscreenChange)
})
</script>

<style scoped>
/* 核心滚动修复 */
.dashboard-view {
  min-height: calc(100vh - 60px);
  padding: 20px;
  box-sizing: border-box;
  background: #1e1e1e;
  color: #fff;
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

.metric-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 20px;
  margin-bottom: 20px;
}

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

.metric-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.3);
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
  display: flex;
  align-items: center;
  gap: 4px;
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
  color: #fff;
}

.question-text {
  line-height: 1.5;
}

.question-meta {
  display: flex;
  align-items: center;
  gap: 8px;
}

.empty-state {
  padding: 40px 0;
}

.chart-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(400px, 1fr));
  gap: 20px;
  margin-bottom: 20px;
}

.chart-card {
  margin-bottom: 20px;
}

.mini-chart-container {
  height: 250px;
  margin-top: 10px;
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
  margin-bottom: 8px;
}

/* 表格暗黑样式 */
:deep(.el-table) {
  background-color: #252525 !important;
  color: #fff !important;
}
:deep(.el-table th) {
  background-color: #2b2b2b !important;
  color: #fff !important;
  border-color: #333 !important;
}
:deep(.el-table td) {
  background-color: #252525 !important;
  color: #fff !important;
  border-color: #333 !important;
}
:deep(.el-table__row:hover > td) {
  background-color: #333 !important;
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
  .chart-row {
    grid-template-columns: 1fr;
  }
}
</style>
