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

    wx.showLoading({ title: '加载热力图...' });

    wx.request({
      url: baseUrl + '/api/heatmap/checkins/public/?page_size=200',
      method: 'GET',
      timeout: 5000,
      success(res) {
        if (res.statusCode === 200 && res.data && res.data.results && res.data.results.length > 0) {
          const raw = res.data.results.slice(0, 200);
          const heatPoints = raw.length <= 100
            ? heatmapUtil.checkinsToHeatPoints(raw, 50)
            : raw.map(p => ({ latitude: p.latitude, longitude: p.longitude, intensity: 0.6 }));
          that._heatPoints = heatPoints;
          const circles = that._buildCircles(heatPoints, that.data.heatOpacity / 100);
          that.setData({ heatCircles: circles, heatPointsCount: heatPoints.length });
          wx.showToast({ title: `加载 ${raw.length} 条真实数据`, icon: 'success', duration: 1500 });
        } else {
          wx.showToast({ title: `无数据(状态${res.statusCode})，使用模拟`, icon: 'none', duration: 1500 });
          that._useDemoData();
        }
      },
      fail(err) {
        wx.showToast({ title: `请求失败: ${err.errMsg || '未知'}`, icon: 'none', duration: 2000 });
        that._useDemoData();
      },
      complete() {
        wx.hideLoading();
      }
    });
  },

  _useDemoData() {
    const points = heatmapUtil.generateDemoHeatData(DEFAULT_LAT, DEFAULT_LNG, 40);
    this._heatPoints = points;
    const circles = this._buildCircles(points, this.data.heatOpacity / 100);
    this.setData({ heatCircles: circles, heatPointsCount: points.length });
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

  /* ========== 定位（节流+上传+坐标确认） ========== */

  onLocateUser() {
    if (this._locateCooldown) {
      wx.showToast({ title: '请稍后再试', icon: 'none', duration: 1000 });
      return;
    }
    this._locateCooldown = true;

    const that = this;
    wx.getLocation({
      type: 'gcj02',
      isHighAccuracy: true,
      success(res) {
        const { latitude, longitude } = res;
        that.setData({ latitude, longitude, scale: 16 });
        try { that.mapCtx.moveToLocation({ latitude, longitude }); } catch (e) {}

        const app = getApp();
        wx.request({
          url: (app ? app.globalData.apiBaseUrl : 'http://127.0.0.1:8000') + '/api/heatmap/checkin/',
          method: 'POST',
          data: { latitude, longitude },
          success(data) {
            if (data.data && data.data.duplicate) {
              wx.showToast({ title: '操作频繁，请稍后再试', icon: 'none', duration: 1500 });
            } else {
              wx.showToast({ title: `已上传 (${latitude.toFixed(4)}, ${longitude.toFixed(4)})`, icon: 'success', duration: 2000 });
            }
            that.fetchRealData();
          },
          fail() {
            wx.showToast({ title: '已定位（上传失败）', icon: 'none', duration: 1500 });
          }
        });
      },
      fail(err) {
        const errMsg = err.errMsg || '';
        if (errMsg.includes('auth deny') || errMsg.includes('authorize')) {
          wx.showModal({
            title: '需要定位权限',
            content: '请在设置中开启定位权限',
            confirmText: '去设置',
            success(r) { if (r.confirm) wx.openSetting(); },
          });
        } else {
          wx.showToast({ title: '定位失败，请检查GPS', icon: 'none', duration: 1500 });
        }
      },
      complete() {
        setTimeout(() => { that._locateCooldown = false; }, 5000);
      }
    });
  },

  /* ========== 重置 & 刷新 ========== */

  onResetView() {
    this.setData({ latitude: DEFAULT_LAT, longitude: DEFAULT_LNG, scale: 15 });
    try { this.mapCtx.moveToLocation({ latitude: DEFAULT_LAT, longitude: DEFAULT_LNG }); } catch (e) {}
    wx.showToast({ title: '已重置', icon: 'none', duration: 1200 });
  },

  onRefreshData() {
    this.fetchRealData();
    wx.showToast({ title: '已刷新', icon: 'success', duration: 1200 });
  },

  onRegionChange() {},

  onShareAppMessage() {
    return { title: '景区热力图', path: '/pages/heatmap/heatmap' };
  }
});
