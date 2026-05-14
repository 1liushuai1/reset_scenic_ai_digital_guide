import { ElMessage } from 'element-plus'
import * as XLSX from 'xlsx'
import { getReport } from '@/api/admin'

/**
 * 导出情感报告（情感趋势 + 热门话题）
 * @param {string} [startDate] - 开始日期 YYYY-MM-DD
 * @param {string} [endDate]   - 结束日期 YYYY-MM-DD
 */
export async function exportReportData(startDate, endDate) {
  // 1. 确定日期范围：参数 > localStorage > 最近7天
  if (!startDate || !endDate) {
    try {
      const saved = JSON.parse(localStorage.getItem('report_date_range'))
      if (saved && saved.start && saved.end) {
        startDate = saved.start
        endDate = saved.end
      }
    } catch {
      // localStorage 数据损坏，忽略
    }
  }

  if (!startDate || !endDate) {
    const now = new Date()
    const weekAgo = new Date(now)
    weekAgo.setDate(now.getDate() - 7)
    endDate = formatDate(now)
    startDate = formatDate(weekAgo)
  }

  // 2. 请求数据
  ElMessage.info('正在导出...')
  try {
    const data = await getReport({ startDate, endDate })

    const wb = XLSX.utils.book_new()

    // ---- Sheet1: 情感趋势 ----
    const emotionRows = []
    if (data.emotion_trend) {
      let total = 0
      for (const date in data.emotion_trend) {
        for (const emotion in data.emotion_trend[date]) {
          total += data.emotion_trend[date][emotion]
        }
      }
      for (const date in data.emotion_trend) {
        for (const emotion in data.emotion_trend[date]) {
          const count = data.emotion_trend[date][emotion]
          const percentage = total > 0 ? ((count / total) * 100).toFixed(2) : 0
          emotionRows.push({
            日期: date,
            情感类型: emotion,
            出现次数: count,
            '占比(%)': Number(percentage),
          })
        }
      }
    }
    const emotionSheet =
      emotionRows.length > 0
        ? XLSX.utils.json_to_sheet(emotionRows)
        : XLSX.utils.aoa_to_sheet([['日期', '情感类型', '出现次数', '占比(%)'], ['（无数据）']])
    XLSX.utils.book_append_sheet(wb, emotionSheet, '情感趋势')

    // ---- Sheet2: 热门话题 ----
    const topics = data.hot_topics || []
    const totalTopics = topics.reduce((sum, t) => sum + t.count, 0)
    const topicRows = topics.map((t) => ({
      关键词: t.word,
      出现次数: t.count,
      '频率(%)': totalTopics > 0 ? parseFloat(((t.count / totalTopics) * 100).toFixed(1)) : 0,
    }))
    const topicSheet =
      topicRows.length > 0
        ? XLSX.utils.json_to_sheet(topicRows)
        : XLSX.utils.aoa_to_sheet([['关键词', '出现次数', '频率(%)'], ['（无数据）']])
    XLSX.utils.book_append_sheet(wb, topicSheet, '热门话题')

    // 文件名
    const now = new Date()
    const stamp = `${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, '0')}${String(now.getDate()).padStart(2, '0')}`
    const filename = `数据分析报告_${stamp}.xlsx`

    XLSX.writeFile(wb, filename)
    ElMessage.success('导出成功')
  } catch (e) {
    ElMessage.error(`导出失败: ${e.message || '未知错误'}`)
  }
}

function formatDate(date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}
