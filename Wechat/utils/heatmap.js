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
function generateDemoHeatData(centerLat, centerLng, count = 30) {
  const points = [];

  const hotspots = [
    { latOffset: 0,      lngOffset: 0,       intensity: 0.95, spread: 0.0003 },
    { latOffset: 0.002,  lngOffset: 0.001,   intensity: 0.85, spread: 0.0004 },
    { latOffset: -0.001, lngOffset: 0.002,   intensity: 0.78, spread: 0.00035 },
    { latOffset: 0.0015, lngOffset: -0.001,  intensity: 0.7,  spread: 0.0005 },
    { latOffset: -0.002, lngOffset: -0.0015, intensity: 0.65, spread: 0.0004 },
    { latOffset: 0.003,  lngOffset: 0.002,   intensity: 0.6,  spread: 0.0003 },
    { latOffset: -0.003, lngOffset: 0.0015,  intensity: 0.55, spread: 0.00045 },
    { latOffset: 0.001,  lngOffset: 0.003,   intensity: 0.5,  spread: 0.0005 },
  ];

  hotspots.forEach(hotspot => {
    const pointsInArea = Math.floor(count / hotspots.length);
    for (let i = 0; i < pointsInArea; i++) {
      const lat = centerLat + hotspot.latOffset + (Math.random() - 0.5) * hotspot.spread * 4;
      const lng = centerLng + hotspot.lngOffset + (Math.random() - 0.5) * hotspot.spread * 4;
      const intensity = hotspot.intensity * (0.6 + Math.random() * 0.4);
      points.push({
        latitude: lat,
        longitude: lng,
        intensity: Math.round(intensity * 100) / 100
      });
    }
  });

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
