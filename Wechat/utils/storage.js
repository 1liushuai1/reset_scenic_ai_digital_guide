// ═══════════════════════════════════════════════════════
//  本地存储模块
//  签到记录 + POI 数据的 wx.Storage 读写
// ═══════════════════════════════════════════════════════

const STORAGE_KEYS = {
  CHECKIN_RECORDS: 'heatmap_checkin_records',
  POI_DATA: 'heatmap_poi_data',
  HEATMAP_CONFIG: 'heatmap_config',
};

// ═══════════════════════════════════════
//  签到记录
// ═══════════════════════════════════════

/**
 * 获取所有签到记录
 * @returns {Array<{ latitude: number, longitude: number, timestamp: number, poiId?: string }>}
 */
function getRecords() {
  try {
    const data = wx.getStorageSync(STORAGE_KEYS.CHECKIN_RECORDS);
    return data ? JSON.parse(data) : [];
  } catch {
    return [];
  }
}

/**
 * 保存签到记录（追加模式）
 * @param {Array} records - 新增签到记录
 */
function saveRecords(records) {
  try {
    const existing = getRecords();
    const merged = [...existing, ...records];
    wx.setStorageSync(STORAGE_KEYS.CHECKIN_RECORDS, JSON.stringify(merged));
    return merged;
  } catch {
    return getRecords();
  }
}

/**
 * 清空所有签到记录
 */
function clearRecords() {
  try {
    wx.setStorageSync(STORAGE_KEYS.CHECKIN_RECORDS, JSON.stringify([]));
  } catch {
    // ignore
  }
}

/**
 * 获取签到总数
 * @returns {number}
 */
function getRecordCount() {
  return getRecords().length;
}

// ═══════════════════════════════════════
//  POI 数据
// ═══════════════════════════════════════

/**
 * 获取自定义 POI 列表
 * @returns {Array|null}
 */
function getPOIs() {
  try {
    const data = wx.getStorageSync(STORAGE_KEYS.POI_DATA);
    return data ? JSON.parse(data) : null;
  } catch {
    return null;
  }
}

/**
 * 保存自定义 POI 列表
 * @param {Array} pois
 */
function savePOIs(pois) {
  try {
    wx.setStorageSync(STORAGE_KEYS.POI_DATA, JSON.stringify(pois));
  } catch {
    // ignore
  }
}

// ═══════════════════════════════════════
//  热力图配置
// ═══════════════════════════════════════

/**
 * 获取热力图配置
 * @returns {{ showHeatmap: boolean, opacity: number }}
 */
function getHeatmapConfig() {
  try {
    const data = wx.getStorageSync(STORAGE_KEYS.HEATMAP_CONFIG);
    return data
      ? JSON.parse(data)
      : { showHeatmap: true, opacity: 1.0 };
  } catch {
    return { showHeatmap: true, opacity: 1.0 };
  }
}

/**
 * 保存热力图配置
 * @param {{ showHeatmap?: boolean, opacity?: number }} config
 */
function saveHeatmapConfig(config) {
  try {
    const existing = getHeatmapConfig();
    const merged = { ...existing, ...config };
    wx.setStorageSync(STORAGE_KEYS.HEATMAP_CONFIG, JSON.stringify(merged));
    return merged;
  } catch {
    return getHeatmapConfig();
  }
}

module.exports = {
  STORAGE_KEYS,
  getRecords,
  saveRecords,
  clearRecords,
  getRecordCount,
  getPOIs,
  savePOIs,
  getHeatmapConfig,
  saveHeatmapConfig,
};
