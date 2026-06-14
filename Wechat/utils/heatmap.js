// ═══════════════════════════════════════════════════════
//  热力图工具模块
//  功能：热力数据生成、颜色映射、地图 circles 生成
// ═══════════════════════════════════════════════════════

/**
 * 热力图配色：蓝 → 青 → 绿 → 黄 → 红
 * 对应冷区到热区的渐变
 */
function getHeatColor(t) {
  t = Math.max(0, Math.min(1, t));

  if (t < 0.25) {
    const s = t / 0.25;
    return { r: 0, g: Math.round(s * 255), b: 255 };
  } else if (t < 0.5) {
    const s = (t - 0.25) / 0.25;
    return { r: 0, g: 255, b: Math.round(255 * (1 - s)) };
  } else if (t < 0.75) {
    const s = (t - 0.5) / 0.25;
    return { r: Math.round(s * 255), g: 255, b: 0 };
  } else {
    const s = (t - 0.75) / 0.25;
    return { r: 255, g: Math.round(255 * (1 - s)), b: 0 };
  }
}

/**
 * 生成 8 位 HEX 颜色 #RRGGBBAA（真机原生 SDK 兼容）
 */
function getHeatRGBA(t, alpha) {
  const c = getHeatColor(t);
  const hex = (n) => n.toString(16).padStart(2, '0');
  const a = Math.round(Math.max(0, Math.min(1, alpha)) * 255);
  return `#${hex(c.r)}${hex(c.g)}${hex(c.b)}${hex(a)}`;
}

/**
 * 热力数据点 → 地图 circles 数组
 * 每个点生成 4 层同心圆，半径随强度缩放
 */
function generateHeatCircles(heatPoints, maxIntensity) {
  const circles = [];

  heatPoints.forEach(point => {
    const ni = Math.max(0, Math.min(1, point.intensity / (maxIntensity || 1)));
    if (ni < 0.05) return;

    const layers = [
      { radius: 20, alpha: 0.55 },
      { radius: 45, alpha: 0.35 },
      { radius: 80, alpha: 0.18 },
      { radius: 130, alpha: 0.07 }
    ];

    layers.forEach(layer => {
      circles.push({
        latitude: point.latitude,
        longitude: point.longitude,
        radius: layer.radius * ni,
        fillColor: getHeatRGBA(ni, layer.alpha),
        color: '#00000000',
        strokeWidth: 0
      });
    });
  });

  return circles;
}

/**
 * 生成模拟热力数据点（围绕灵山景区 8 个热门区域）
 */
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
];

function generateDemoHeatData() {
  const points = [];
  const spread = 0.0005;

  // 景点周边密集点
  SCENIC_SPOTS.forEach(spot => {
    const count = Math.round(spot.intensity * 3);
    for (let i = 0; i < count; i++) {
      const lat = spot.lat + (Math.random() - 0.5) * spread;
      const lng = spot.lng + (Math.random() - 0.5) * spread;
      const intensity = spot.intensity * (0.6 + Math.random() * 0.4);
      points.push({
        latitude: lat,
        longitude: lng,
        intensity: Math.round(intensity * 100) / 100
      });
    }
  });

  // 景点间路径沿途撒点
  for (let a = 0; a < SCENIC_SPOTS.length; a++) {
    for (let b = a + 1; b < SCENIC_SPOTS.length; b++) {
      const from = SCENIC_SPOTS[a], to = SCENIC_SPOTS[b];
      const dist = Math.abs(to.lat - from.lat) + Math.abs(to.lng - from.lng);
      if (dist > 0.004) continue;  // 远距离景点不加路径点
      const n = Math.max(1, Math.round(1 * (0.005 / Math.max(0.001, dist))));
      for (let i = 0; i < n; i++) {
        const t = Math.random();
        const lat = from.lat + (to.lat - from.lat) * t + (Math.random() - 0.5) * spread * 0.6;
        const lng = from.lng + (to.lng - from.lng) * t + (Math.random() - 0.5) * spread * 0.6;
        const avgIntensity = (from.intensity + to.intensity) / 2 * (0.4 + Math.random() * 0.3);
        points.push({
          latitude: lat,
          longitude: lng,
          intensity: Math.round(avgIntensity * 100) / 100
        });
      }
    }
  }

  return points;
}

/**
 * 签到记录 → 热力点（空间聚类 50m + 强度归一化）
 */
function checkinsToHeatPoints(checkins, clusterRadiusMeters = 50) {
  if (!checkins || !checkins.length) return [];

  const latPerMeter = 1 / 111320;
  const lngPerMeter = 1 / (111320 * Math.cos((31.423 * Math.PI) / 180));
  const clusters = [];

  for (const c of checkins) {
    let found = false;
    for (const cluster of clusters) {
      const dLat = (c.latitude - cluster.latitude) / latPerMeter;
      const dLng = (c.longitude - cluster.longitude) / lngPerMeter;
      if (Math.sqrt(dLat * dLat + dLng * dLng) < clusterRadiusMeters) {
        cluster.latitude = (cluster.latitude * cluster.count + c.latitude) / (cluster.count + 1);
        cluster.longitude = (cluster.longitude * cluster.count + c.longitude) / (cluster.count + 1);
        cluster.count += 1;
        found = true;
        break;
      }
    }
    if (!found) clusters.push({ latitude: c.latitude, longitude: c.longitude, count: 1 });
  }

  const maxCount = Math.max(...clusters.map(cl => cl.count));
  return clusters.map(cl => ({
    latitude: cl.latitude,
    longitude: cl.longitude,
    intensity: cl.count / maxCount,
    count: cl.count,
  }));
}

module.exports = {
  getHeatColor,
  getHeatRGBA,
  generateHeatCircles,
  generateDemoHeatData,
  checkinsToHeatPoints,
};
