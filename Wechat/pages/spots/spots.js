// ═══════════════════════════════════════════════════════
//   景点导览
//   替换 /images/spots/ 下的照片即可更新所有景点图片
// ═══════════════════════════════════════════════════════

const app = getApp();

Page({
  data: {
    searchText: '',
    activeCategory: 'all',
    categories: [
      { key: 'all',  name: '全部景点' },
      { key: 'must', name: '必打卡' },
      { key: 'hall', name: '殿堂建筑' },
      { key: 'view', name: '自然风光' },
      { key: 'svc',  name: '服务设施' },
    ],
    spots: [
      {
        id: 'lingshan-buddha', name: '灵山大佛', rating: '4.9',
        category: 'must',
        image: 's1-buddha.jpg',
        description: '88米高青铜释迦牟尼立像，世界最高青铜佛像之一，灵山胜境标志性景观，远眺近观皆震撼人心。',
        tags: ['必打卡', '佛教圣地', '青铜巨像'],
      },
      {
        id: 'fan-palace', name: '灵山梵宫', rating: '4.9',
        category: 'hall',
        image: 's2-fangong.jpg',
        description: '融合汉藏佛教建筑风格的艺术殿堂，内部金碧辉煌，珍藏大量佛教艺术瑰宝，堪称"东方卢浮宫"。',
        tags: ['必打卡', '建筑艺术', '佛教圣殿'],
      },
      {
        id: 'nine-dragon', name: '九龙灌浴', rating: '4.8',
        category: 'must',
        image: 's3-jiulong.jpg',
        description: '大型动态音乐群雕，再现释迦牟尼诞生时"九龙灌浴、花开见佛"的神圣场景，每日定时表演。',
        tags: ['必打卡', '动态表演', '佛教典故'],
      },
      {
        id: 'five-mudra', name: '五印坛城', rating: '4.7',
        category: 'hall',
        image: 's4-tancheng.jpg',
        description: '藏传佛教风格的坛城建筑，展示藏传佛教艺术与法器，浓厚的藏文化氛围令人流连忘返。',
        tags: ['藏传佛教', '建筑精品', '文化体验'],
      },
      {
        id: 'ashoka-pillar', name: '阿育王柱', rating: '4.6',
        category: 'hall',
        image: 's5-ashoka.jpg',
        description: '仿印度阿育王石柱建造，柱身雕刻精美佛教图案，象征着中印两国悠久的佛教文化交流历史。',
        tags: ['历史遗迹', '中印交流', '石刻艺术'],
      },
      {
        id: 'first-palm', name: '天下第一掌', rating: '4.7',
        category: 'must',
        image: 's6-palm.jpg',
        description: '按灵山大佛右手原样复制、高达11.7米的巨型铜铸佛手，游客可亲手触摸，祈福纳祥。',
        tags: ['必打卡', '祈福圣地', '互动体验'],
      },
      {
        id: 'hundred-children', name: '百子戏弥勒', rating: '4.5',
        category: 'must',
        image: 's7-baizi.jpg',
        description: '大型铜雕群像，百名天真活泼的童子围绕弥勒佛嬉戏，寓意人间欢喜、自在安康。',
        tags: ['铜雕艺术', '弥勒文化', '亲子友好'],
      },
      {
        id: 'lingshan-vihara', name: '灵山精舍', rating: '4.6',
        category: 'svc',
        image: 's9-jingshe.jpg',
        description: '景区内的禅修住宿场所，提供素斋体验与禅修课程，让游客深度感受宁静的佛教生活方式。',
        tags: ['住宿禅修', '素食体验', '心灵休憩'],
      },
      {
        id: 'scenic-lake', name: '胜境湖', rating: '4.5',
        category: 'view',
        image: 's10-lake.jpg',
        description: '景区内静谧的自然湖泊，湖光山色与远处大佛倒影相映成趣，是拍照打卡的绝佳取景地。',
        tags: ['自然风光', '拍照胜地', '休闲漫步'],
      },
    ],
    filteredSpots: [],
  },

  onLoad(options) {
    this.setData({ filteredSpots: this.data.spots });
    if (options.id) {
      const spot = this.data.spots.find(s => s.id === options.id);
      if (spot) {
        this.setData({ activeCategory: spot.category });
        this.filterSpots();
      }
    }
  },

  onSearch(e) { this.setData({ searchText: e.detail.value }); this.filterSpots(); },

  switchCategory(e) { this.setData({ activeCategory: e.currentTarget.dataset.key }); this.filterSpots(); },

  filterSpots() {
    let list = this.data.spots;
    if (this.data.activeCategory !== 'all') list = list.filter(s => s.category === this.data.activeCategory);
    const kw = this.data.searchText.toLowerCase();
    if (kw) list = list.filter(s => s.name.includes(kw) || s.description.includes(kw) || s.tags.some(t => t.includes(kw)));
    this.setData({ filteredSpots: list });
  },

  goToChat(e) {
    const q = e.currentTarget.dataset.quick || '';
    if (q) app.globalData.quickQuestion = q;
    wx.switchTab({ url: '/pages/chat/chat' });
  },

  onShareAppMessage() { return { title: '灵山胜境 · 九大景点', path: '/pages/spots/spots' }; },
});
