<template>
  <div class="dashboard-view" ref="scrollContainer">
    <div class="page-header">
      <h2>管理后台仪表盘</h2>
      <p>实时监控系统运行状态和用户互动情况</p>
    </div>

    <!-- 指标卡片 -->
    <div class="metric-cards">
      <div class="metric-card neon-border">
        <el-card shadow="never">
          <div class="metric-content">
            <div class="metric-icon">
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
      </div>

      <div class="metric-card neon-border">
        <el-card shadow="never">
          <div class="metric-content">
            <div class="metric-icon">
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
      </div>

      <div class="metric-card neon-border">
        <el-card shadow="never">
          <div class="metric-content">
            <div class="metric-icon">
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
              <span :class="getTrendClass(interactionVsYesterday)">{{
                interactionVsYesterday
              }}</span>
            </span>
          </div>
        </el-card>
      </div>

      <div class="metric-card neon-border">
        <el-card shadow="never">
          <div class="metric-content">
            <div class="metric-icon">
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
    </div>

    <!-- 热门问题表格 -->
    <div class="hot-questions-card neon-border">
      <el-card shadow="never">
        <template #header>
          <div class="card-header">
            <span>今日热门问题 TOP5</span>
            <el-button link :icon="Refresh" @click="fetchDashboardData">刷新</el-button>
          </div>
        </template>

        <el-table
          v-loading="loading"
          :data="dashboardData.hot_questions"
          style="width: 100%"
          max-height="400"
        >
          <el-table-column prop="question" label="问题内容" min-width="300">
            <template #default="{ row }">
              <div class="question-cell">
                <div class="question-text">{{ row.question }}</div>
                <div class="question-meta">
                  <el-tag size="small" type="info">出现 {{ row.count }} 次</el-tag>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="120" fixed="right">
            <template #default="{ row }">
              <el-button link @click="viewQuestionDetail(row)">查看详情</el-button>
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
    </div>

    <!-- 满意度趋势 3D 折线图 -->
    <div class="chart-card neon-border">
      <el-card shadow="never">
        <template #header>
          <div class="card-header">
            <span>满意度趋势分析 (3D折线图)</span>
            <div class="chart-actions">
              <el-radio-group v-model="chartType" size="small">
                <el-radio-button label="line">折线图</el-radio-button>
                <el-radio-button label="bar">柱状图</el-radio-button>
              </el-radio-group>
              <el-button link :icon="Refresh" @click="refreshChart">刷新</el-button>
            </div>
          </div>
        </template>

        <div class="chart-container" @wheel.prevent="handleChartWheel">
          <div ref="satisfactionChartRef" style="width: 100%; height: 500px"></div>
        </div>

        <div class="chart-description">
          <p>展示满意度趋势，x轴为日期，y轴为平均响应延迟（越低越好），z轴为服务人次</p>
        </div>
      </el-card>
    </div>

    <!-- 数据概览 -->
    <div class="overview-card neon-border">
      <el-card shadow="never">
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
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, nextTick, computed, watch, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { User, UserFilled, ChatDotRound, Clock, Refresh } from '@element-plus/icons-vue'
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

// 图表引用和滚动容器
const satisfactionChartRef = ref(null)
const scrollContainer = ref(null)
let satisfactionChart = null

// 计算属性
const totalInteractions = computed(() => {
  return dashboardData.today_interaction_count || 0
})

const avgLatency = computed(() => {
  if (dashboardData.today_avg_latency === null || dashboardData.today_avg_latency === undefined)
    return '--'
  return dashboardData.today_avg_latency.toFixed(2)
})

// 趋势数据（实时计算）
const todayVsYesterday = ref('—')
const weekVsLastWeek = ref('—')
const interactionVsYesterday = ref('—')
const latencyVsYesterday = ref('—')

const lastUpdateTime = ref('--')
const avgSessionDuration = ref('--')
const satisfactionRate = ref('--')
const systemAvailability = ref('--')

// 手动滚动容器（用于图表区域）
function handleChartWheel(event) {
  if (!scrollContainer.value) return
  const delta = event.deltaY
  scrollContainer.value.scrollTop += delta
}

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

    lastUpdateTime.value = new Date().toLocaleString('zh-CN')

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

// 渲染满意度趋势3D折线图（增强霓虹配色）
function renderSatisfactionChart() {
  if (!satisfactionChartRef.value) return

  if (satisfactionChart) {
    satisfactionChart.dispose()
  }

  satisfactionChart = echarts.init(satisfactionChartRef.value)

  const trendData = dashboardData.satisfaction_trend || []
  if (trendData.length === 0) {
    satisfactionChart.setOption({
      title: {
        text: '暂无数据',
        left: 'center',
        top: 'center',
        textStyle: { color: '#fff' },
      },
      backgroundColor: 'transparent',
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
      backgroundColor: 'rgba(10, 30, 60, 0.95)',
      borderColor: '#00f0ff',
      borderWidth: 2,
      textStyle: { color: '#fff' },
      formatter: function (params) {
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
      inRange: {
        color: ['#00f0ff', '#ff00ff'],
      },
    },
    xAxis3D: {
      type: 'category',
      data: dates,
      name: '日期',
      axisLabel: { color: '#eef5ff', fontWeight: 'bold' },
      axisLine: { lineStyle: { color: '#00f0ff', width: 2 } },
      nameTextStyle: { color: '#00f0ff', fontSize: 14, fontWeight: 'bold' },
    },
    yAxis3D: {
      type: 'value',
      name: '平均延迟 (ms)',
      axisLabel: { color: '#eef5ff' },
      axisLine: { lineStyle: { color: '#00f0ff', width: 2 } },
      nameTextStyle: { color: '#00f0ff', fontSize: 14, fontWeight: 'bold' },
    },
    zAxis3D: {
      type: 'value',
      name: '互动次数',
      axisLabel: { color: '#eef5ff' },
      axisLine: { lineStyle: { color: '#00f0ff', width: 2 } },
      nameTextStyle: { color: '#00f0ff', fontSize: 14, fontWeight: 'bold' },
    },
    grid3D: {
      boxWidth: 200,
      boxDepth: 80,
      viewControl: {
        distance: 300,
        rotateSensitivity: 1,
        zoomSensitivity: 0, // ✅ 禁用滚轮缩放图表
      },
      axisPointer: { lineStyle: { color: '#00f0ff' } },
    },
    series: [
      {
        type: chartType.value === 'line' ? 'line3D' : 'bar3D',
        data: lineData,
        lineStyle: { width: 4, color: '#00f0ff', shadowBlur: 10, shadowColor: '#00f0ff' },
        itemStyle: { color: '#ff00ff', borderWidth: 2, borderColor: '#fff' },
      },
    ],
  }

  satisfactionChart.setOption(option)
}

// 刷新图表
function refreshChart() {
  renderSatisfactionChart()
}

// 查看问题详情
function viewQuestionDetail(row) {
  ElMessage.info(`查看问题详情: ${row.question}`)
}

const handleResize = () => {
  if (satisfactionChart) satisfactionChart.resize()
}

onMounted(() => {
  fetchDashboardData()
  window.addEventListener('resize', handleResize)
})

watch(chartType, () => {
  renderSatisfactionChart()
})

onUnmounted(() => {
  if (satisfactionChart) {
    satisfactionChart.dispose()
    satisfactionChart = null
  }
  window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
/* ========== 整体背景 - 深邃星空霓虹 ========== */
.dashboard-view {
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

/* 动态星空光点效果 */
.dashboard-view::before {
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

/* 滚动条 - 霓虹光效 */
.dashboard-view::-webkit-scrollbar {
  width: 8px;
}
.dashboard-view::-webkit-scrollbar-track {
  background: rgba(10, 20, 40, 0.6);
  border-radius: 4px;
}
.dashboard-view::-webkit-scrollbar-thumb {
  background: linear-gradient(180deg, #00f0ff, #ff00ff);
  border-radius: 4px;
  box-shadow: 0 0 8px #00f0ff;
}

/* 页面标题霓虹闪烁 */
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

/* 指标卡片网格 */
.metric-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 24px;
  margin-bottom: 24px;
  position: relative;
  z-index: 2;
}

/* 基础卡片容器 - 增强悬浮效果 */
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

/* 卡片内部透明 */
:deep(.el-card) {
  background: transparent !important;
  border: none !important;
  box-shadow: none !important;
  position: relative;
  z-index: 2;
}

/* 指标内容样式增强 */
.metric-content {
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 16px;
}
.metric-icon {
  width: 56px;
  height: 56px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 28px;
  background: linear-gradient(135deg, rgba(0, 240, 255, 0.2), rgba(255, 0, 255, 0.2));
  box-shadow: 0 0 12px rgba(0, 240, 255, 0.6);
  transition: all 0.3s;
  animation: iconPulse 2s infinite;
}
@keyframes iconPulse {
  0% {
    box-shadow: 0 0 0 0 rgba(0, 240, 255, 0.4);
  }
  70% {
    box-shadow: 0 0 0 10px rgba(0, 240, 255, 0);
  }
  100% {
    box-shadow: 0 0 0 0 rgba(0, 240, 255, 0);
  }
}
.metric-card:hover .metric-icon {
  transform: scale(1.05);
  box-shadow: 0 0 20px #00f0ff;
}
.metric-info {
  flex: 1;
}
.metric-value {
  font-size: 32px;
  font-weight: bold;
  color: #ffffff;
  text-shadow: 0 0 10px rgba(0, 240, 255, 0.8);
  letter-spacing: 1px;
}
.metric-label {
  font-size: 14px;
  color: #cfe6ff;
  text-transform: uppercase;
  letter-spacing: 1px;
}
.metric-footer {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid rgba(0, 240, 255, 0.3);
}
.metric-trend {
  font-size: 13px;
  color: #a0b0d0;
}
.trend-up {
  color: #00ff88 !important;
  text-shadow: 0 0 6px #00ff88;
  font-weight: bold;
}
.trend-down {
  color: #ff4466 !important;
  text-shadow: 0 0 6px #ff4466;
  font-weight: bold;
}

/* 表格头部 */
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  color: #ffffff;
  font-size: 16px;
  font-weight: 600;
  text-shadow: 0 0 6px #00f0ff;
}

/* 表格样式 - 完全统一深色背景，无hover、无条纹、无灰色 */
:deep(.el-table) {
  background: transparent !important;
  color: #eef5ff !important;
  font-size: 14px;
}
:deep(.el-table th) {
  background: rgba(15, 25, 55, 0.7) !important;
  color: #00f0ff !important;
  border-bottom: 2px solid #00f0ff !important;
  text-shadow: 0 0 6px #00f0ff;
  font-weight: 600;
}
:deep(.el-table td) {
  color: #cfe6ff !important;
  border-bottom: 1px solid rgba(0, 240, 255, 0.2) !important;
  background-color: rgba(10, 18, 45, 0.95) !important;
}
:deep(.el-table__row:hover) {
  background: transparent !important;
}
.question-text {
  color: #ffffff;
  font-weight: 500;
}
.question-meta {
  margin-top: 6px;
}

/* 按钮霓虹 */
:deep(.el-button--link) {
  color: #00f0ff !important;
  text-shadow: 0 0 6px #00f0ff;
  font-weight: 500;
}
:deep(.el-button--link:hover) {
  color: #ffffff !important;
  text-shadow: 0 0 12px #ff00ff;
}

/* 图表卡片内样式 */
.chart-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}
.chart-container {
  margin: 20px 0;
  border-radius: 12px;
  background: rgba(5, 10, 25, 0.4);
  padding: 8px;
}
.chart-description {
  color: #a0b0d0;
  font-size: 13px;
  text-align: center;
}

/* 数据概览卡片 */
.overview-content {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 20px;
}
.overview-item {
  padding: 16px;
  background: rgba(12, 20, 45, 0.5);
  border-radius: 12px;
  border: 1px solid rgba(0, 240, 255, 0.3);
  transition: all 0.3s;
  text-align: center;
}
.overview-item:hover {
  transform: translateY(-3px);
  border-color: #00f0ff;
  box-shadow: 0 0 15px rgba(0, 240, 255, 0.4);
  background: rgba(0, 240, 255, 0.1);
}
.overview-label {
  font-size: 14px;
  color: #cfe6ff;
  margin-bottom: 8px;
  letter-spacing: 1px;
}
.overview-value {
  font-size: 22px;
  font-weight: bold;
  color: #ffffff;
  text-shadow: 0 0 8px #00f0ff;
}

/* 单选按钮霓虹增强 */
:deep(.el-radio-button__inner) {
  background: rgba(12, 20, 45, 0.9);
  border-color: #00f0ff;
  color: #cfe6ff;
  font-weight: 500;
  transition: all 0.2s;
}
:deep(.el-radio-button.is-active .el-radio-button__inner) {
  background: linear-gradient(90deg, #00f0ff, #ff00ff);
  border-color: #ffffff;
  color: #fff;
  box-shadow: 0 0 12px #00f0ff;
  text-shadow: 0 0 4px #fff;
}

/* 响应式 */
@media (max-width: 768px) {
  .metric-cards {
    grid-template-columns: 1fr;
  }
  .overview-content {
    grid-template-columns: 1fr;
  }
}
</style>

<!-- 全局：真正会变色的流动渐变边框（增强版） -->
<style>
.dashboard-view .neon-border::before {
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
.dashboard-view .neon-border::after {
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
