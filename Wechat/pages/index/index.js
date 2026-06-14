// ═══════════════════════════════════════════════════════
//   首页
// ═══════════════════════════════════════════════════════

const app = getApp();

Page({
  data: {
    statusBarHeight: 0,

    // 快捷功能入口
    quickActions: [
      { key: 'ticket',  label: '门票价格',     icon: 'ticket',  bg: '#F0EFEA', query: '景区门票多少钱？有什么优惠政策？' },
      { key: 'route',   label: '游览路线',     icon: 'route',   bg: '#EDF2F0', query: '请推荐一条灵山一日游最佳路线' },
      { key: 'perform', label: '演出时间',     icon: 'perform', bg: '#F4EFE8', query: '九龙灌浴和梵宫表演时间是什么时候？' },
      { key: 'traffic', label: '交通指南',     icon: 'traffic', bg: '#EDF1F5', query: '去灵山胜境怎么走？交通指南' },
    ],

    // 热门景点卡片（真实图片路径，替换 /images/spots/ 下的照片即可）
    hotSpots: [
      { id: 'lingshan-buddha', name: '灵山大佛',   desc: '88米青铜释迦牟尼立像',  image: 's1-buddha.jpg' },
      { id: 'fan-palace',      name: '灵山梵宫',   desc: '佛教文化艺术殿堂',      image: 's2-fangong.jpg' },
      { id: 'nine-dragon',     name: '九龙灌浴',   desc: '动态群雕音乐表演',      image: 's3-jiulong.jpg' },
      { id: 'five-mudra',      name: '五印坛城',   desc: '藏传佛教艺术建筑',      image: 's4-tancheng.jpg' },
      { id: 'ashoka-pillar',   name: '阿育王柱',   desc: '中印佛教文化交流',      image: 's5-ashoka.jpg' },
      { id: 'first-palm',      name: '天下第一掌', desc: '巨型铜铸佛手祈福',      image: 's6-palm.jpg' },
    ],

    // 游览服务
    serviceList: [
      { id: 1, icon: '时', iconBg: '#F5EDE0', iconColor: '#C4953A', label: '开放时间', value: '07:30 - 17:30',    query: '景区开放时间' },
      { id: 2, icon: '票', iconBg: '#F0E8DB', iconColor: '#B8803A', label: '门票价格', value: '成人 210 元起',     query: '门票价格和优惠政策' },
      { id: 3, icon: '食', iconBg: '#EDF0E5', iconColor: '#7A8B5A', label: '素斋餐饮', value: '素斋堂 · 特色小吃', query: '景区内有什么好吃的？' },
      { id: 4, icon: '宿', iconBg: '#E5EDF2', iconColor: '#5A7A8B', label: '住宿指引', value: '灵山精舍',           query: '景区附近住宿推荐' },
      { id: 5, icon: '图', iconBg: '#E8EEF3', iconColor: '#5A8098', label: '景区地图', value: '查看游览地图',      query: '景区地图和导览' },
      { id: 6, icon: '联', iconBg: '#F0E8EE', iconColor: '#8B6A7A', label: '联系电话', value: '0510-8568XXXX',     query: '景区联系电话' },
    ],
  },

  onLoad() {
    this.setData({
      statusBarHeight: app.globalData.statusBarHeight || 20,
    });
  },

  onShow() {
    app.checkLoginStatus();
  },

  goToChat(e) {
    const quick = e.currentTarget?.dataset?.quick || '';
    if (quick) app.globalData.quickQuestion = quick;
    wx.switchTab({ url: '/pages/chat/chat' });
  },

  goToSpots() {
    wx.navigateTo({ url: '/pages/spots/spots' });
  },

  goToSpotDetail(e) {
    const id = e.currentTarget.dataset.id;
    wx.navigateTo({ url: `/pages/spots/spots?id=${id}` });
  },

  onShareAppMessage() {
    return {
      title: '灵山胜境 · AI智慧导览',
      path: '/pages/index/index',
    };
  },
});
