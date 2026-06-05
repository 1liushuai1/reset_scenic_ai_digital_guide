// ═══════════════════════════════════════════════════════
//  POI 管理器
//  灵山胜境景区默认景点坐标 + 签到→热力点转换
// ═══════════════════════════════════════════════════════

const heatmap = require('./heatmap.js');
const storage = require('./storage.js');

// 灵山胜境默认景点坐标
const DEFAULT_POIS = [
  { id: 'lingshan-buddha', name: '灵山大佛',   latitude: 31.4235, longitude: 120.1010 },
  { id: 'fan-palace',      name: '灵山梵宫',   latitude: 31.4225, longitude: 120.1002 },
  { id: 'nine-dragon',     name: '九龙灌浴',   latitude: 31.4228, longitude: 120.0995 },
  { id: 'five-mudra',      name: '五印坛城',   latitude: 31.4232, longitude: 120.1005 },
  { id: 'ashoka-pillar',   name: '阿育王柱',   latitude: 31.4230, longitude: 120.0990 },
  { id: 'first-palm',      name: '天下第一掌', latitude: 31.4220, longitude: 120.0985 },
  { id: 'xiangfu-temple',  name: '祥符禅寺',   latitude: 31.4238, longitude: 120.1015 },
  { id: 'manfei-dragon',   name: '曼飞龙塔',   latitude: 31.4222, longitude: 120.1018 },
  { id: 'jixiang-song',    name: '降魔浮雕',   latitude: 31.4240, longitude: 120.0998 },
  { id: 'baizi-stage',     name: '百子戏弥勒', latitude: 31.4218, longitude: 120.0988 },
];

/**
 * 获取所有 POI
 * @returns {Array}
 */
function getAllPOIs() {
  const stored = storage.getPOIs();
  return stored && stored.length ? stored : DEFAULT_POIS;
}

/**
 * 获取默认 POI（始终返回内置列表，用于初始化）
 * @returns {Array}
 */
function getDefaultPOIs() {
  return DEFAULT_POIS;
}

/**
 * GPS 坐标匹配最近 POI
 * @param {number} lat - 当前纬度
 * @param {number} lng - 当前经度
 * @returns {{ poi: object, distance: number } | null}
 */
function findNearestPOI(lat, lng) {
  const pois = getAllPOIs();
  if (!pois.length) return null;

  const latPerMeter = 1 / 111320;
  const lngPerMeter = 1 / (111320 * Math.cos((lat * Math.PI) / 180));

  let nearest = null;
  let minDist = Infinity;

  for (const poi of pois) {
    const dLat = (lat - poi.latitude) / latPerMeter;
    const dLng = (lng - poi.longitude) / lngPerMeter;
    const dist = Math.sqrt(dLat * dLat + dLng * dLng);
    if (dist < minDist) {
      minDist = dist;
      nearest = poi;
    }
  }

  return nearest ? { poi: nearest, distance: Math.round(minDist) } : null;
}

/**
 * 签到记录 → 热力图 circles
 * 完整管道：签到记录 → 空间聚类 → 热力点 → circles
 * @param {Array<{ latitude: number, longitude: number }>} checkins
 * @returns {Array} circles 数组
 */
function checkinsToHeatCircles(checkins) {
  const heatPoints = heatmap.checkinsToHeatPoints(checkins, 50);
  return heatmap.generateHeatCircles(heatPoints);
}

/**
 * 初始化演示数据（首次启动自动写入）
 * 每个默认 POI 周围生成 3-8 个随机签到点
 */
function initDemoData() {
  const existing = storage.getRecords();
  if (existing && existing.length > 0) return; // 已有数据，跳过

  const basePoints = DEFAULT_POIS.map((p) => ({
    latitude: p.latitude,
    longitude: p.longitude,
  }));

  // 每个景点生成不同数量的签到点，模拟真实热度差异
  const countsByPoi = [8, 7, 6, 5, 4, 4, 3, 3, 3, 3]; // 热门景点签到更多
  const allCheckins = [];

  for (let i = 0; i < basePoints.length; i++) {
    const count = countsByPoi[i] || 4;
    const spread = 40 + Math.random() * 60; // 40-100m 随机散布
    const batch = heatmap.generateMockCheckins([basePoints[i]], spread, count);
    allCheckins.push(...batch);
  }

  storage.saveRecords(allCheckins);
  return allCheckins;
}

module.exports = {
  DEFAULT_POIS,
  getAllPOIs,
  getDefaultPOIs,
  findNearestPOI,
  checkinsToHeatCircles,
  initDemoData,
};
