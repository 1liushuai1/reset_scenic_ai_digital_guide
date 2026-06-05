// ═══════════════════════════════════════════════════════
//   景区热力图
// ═══════════════════════════════════════════════════════

const heatmapUtil = require('../../utils/heatmap.js');

const DEFAULT_LAT = 31.423;
const DEFAULT_LNG = 120.10;

Page({
  data: {
    latitude: DEFAULT_LAT,
    longitude: DEFAULT_LNG,
    scale: 15,
    heatmapVisible: true,
    heatOpacity: 70,
    heatCircles: [],
    heatPointsCount: 0,
    _heatPoints: []
  },

  onLoad() {
    this.fetchRealData();
  },

  onReady() {
    this.mapCtx = wx.createMapContext('heatmapMap', this);
  },

  /* ========== 从后端拉取真实数据 ========== */

  fetchRealData() {
    const that = this;
    const app = getApp();
    const baseUrl = app ? app.globalData.apiBaseUrl : 'http://127.0.0.1:8000';

    wx.request({
      url: baseUrl + '/api/heatmap/checkins/public/',
      method: 'GET',
      success(res) {
        if (res.data && res.data.results && res.data.results.length > 0) {
          // 空间聚类 → 热力点
          const heatPoints = heatmapUtil.checkinsToHeatPoints(res.data.results, 50);
          that._heatPoints = heatPoints;
          const circles = that._buildCircles(heatPoints, that.data.heatOpacity / 100);
          that.setData({
            heatCircles: circles,
            heatPointsCount: heatPoints.length
          });
        } else {
          // 无真实数据，模拟兜底
          that._useDemoData();
        }
      },
      fail() {
        // 网络失败，模拟兜底
        that._useDemoData();
      }
    });
  },

  _useDemoData() {
    const points = heatmapUtil.generateDemoHeatData(DEFAULT_LAT, DEFAULT_LNG, 40);
    this._heatPoints = points;
    const circles = this._buildCircles(points, this.data.heatOpacity / 100);
    this.setData({
      heatCircles: circles,
      heatPointsCount: points.length
    });
  },

  _buildCircles(points, alphaFactor) {
    const adjusted = points.map(p => ({
      ...p,
      intensity: Math.max(0.05, p.intensity * alphaFactor)
    }));
    return heatmapUtil.generateHeatCircles(adjusted, 1.0);
  },

  /* ========== 热力图开关 ========== */

  onToggleHeatmap(e) {
    this.setData({ heatmapVisible: e.detail.value });
  },

  /* ========== 透明度调节 ========== */

  onOpacityChange(e) {
    const opacity = e.detail.value;
    this.setData({ heatOpacity: opacity });
    if (this._heatPoints.length > 0) {
      const circles = this._buildCircles(this._heatPoints, opacity / 100);
      this.setData({ heatCircles: circles });
    }
  },

  /* ========== 定位 ========== */

  onLocateUser() {
    const that = this;
    wx.getLocation({
      type: 'gcj02',
      isHighAccuracy: true,
      success(res) {
        const { latitude, longitude } = res;
        that.setData({ latitude, longitude, scale: 16 });
        that.mapCtx.moveToLocation({ latitude, longitude });

        // 上传并刷新真实数据
        const app = getApp();
        wx.request({
          url: (app ? app.globalData.apiBaseUrl : 'http://127.0.0.1:8000') + '/api/heatmap/checkin/',
          method: 'POST',
          data: { latitude, longitude },
          success() {
            wx.showToast({ title: '已定位并上传', icon: 'success', duration: 1200 });
            that.fetchRealData(); // 上传后刷新热力图
          },
          fail() {
            wx.showToast({ title: '已定位（上传失败）', icon: 'none', duration: 1500 });
          }
        });
      },
      fail(err) {
        console.log('定位失败:', err);
        wx.showToast({ title: '定位失败，请检查权限', icon: 'none', duration: 1500 });
      }
    });
  },

  /* ========== 重置 & 刷新 ========== */

  onResetView() {
    this.setData({
      latitude: DEFAULT_LAT,
      longitude: DEFAULT_LNG,
      scale: 15
    });
    this.mapCtx.moveToLocation({
      latitude: DEFAULT_LAT,
      longitude: DEFAULT_LNG
    });
    wx.showToast({ title: '已重置', icon: 'none', duration: 1200 });
  },

  onRefreshData() {
    this.fetchRealData();
    wx.showToast({ title: '已刷新', icon: 'success', duration: 1200 });
  },

  onRegionChange() {},

  onShareAppMessage() {
    return {
      title: '景区热力图',
      path: '/pages/heatmap/heatmap'
    };
  }
});
