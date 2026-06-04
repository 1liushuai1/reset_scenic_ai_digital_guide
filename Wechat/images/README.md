# 图片资源替换指南

将所有占位图片替换为您拍摄的真实景区照片，即可完美呈现。

## 目录结构

```
images/
├── hero-bg.png          # 首页头部大图（推荐 750×440 像素）
├── share-cover.png      # 分享封面图（推荐 500×400 像素）
├── tab-*.png            # 底部导航图标（81×81 像素，程序自动生成）
├── icons/
│   ├── ticket.png       # 门票价格图标
│   ├── route.png        # 游览路线图标
│   ├── perform.png      # 演出时间图标
│   ├── traffic.png      # 交通指南图标
│   ├── guide-avatar.png # AI 导游头像（聊天页，圆形裁剪）
│   └── user-avatar.png  # 用户默认头像（圆形裁剪）
└── spots/
    ├── s1-buddha.jpg    # 大佛灵山
    ├── s2-fangong.jpg   # 灵山梵宫
    ├── s3-jiulong.jpg   # 九龙灌浴
    ├── s4-tancheng.jpg  # 五印坛城
    ├── s5-ashoka.jpg    # 阿育王柱
    ├── s6-palm.jpg      # 天下第一掌
    ├── s7-baizi.jpg     # 百子戏弥勒
    ├── s8-wanfo.jpg     # 万佛殿
    ├── s9-jingshe.jpg   # 灵山精舍
    ├── s10-lake.jpg     # 胜境湖
    ├── s11-suzhai.jpg   # 素斋堂
    └── s12-bell.jpg     # 金刚钟
```

## 快速替换步骤

### 1. 景点照片（最重要）

拍摄或获取 12 个景点的横版照片，建议尺寸 **600×400 像素以上**，JPG 格式：

- 找到 `images/spots/` 目录
- 将您的照片重命名为对应的文件名（如 `s1-buddha.jpg`）
- 直接覆盖即可，小程序会自动读取新图片

> 💡 首页热门景点滚动区域会使用前 6 张图片（s1～s6），景点列表页使用全部 12 张。

### 2. 首页头图

- 替换 `images/hero-bg.png` 为一张灵山全景或标志性景观图
- 推荐尺寸：750×440 像素，JPG/PNG 均可

### 3. 功能图标

- `images/icons/` 下是快捷功能图标（门票、路线、演出、交通）
- 推荐 96×96 像素 PNG，透明背景，单色简约风格
- 不需要太复杂，简单的线性图标即可

### 4. 头像

- `images/icons/guide-avatar.png` — AI 导游头像，建议方形 PNG，会被裁剪为圆形
- `images/icons/user-avatar.png` — 默认用户头像

### 5. 底部导航图标（可选）

当前为程序自动生成的纯色圆形图标。如需替换：

- 准备 6 个 81×81 像素的 PNG 图标
- 覆盖 `images/tab-*.png` 文件
- 建议使用简约线性风格，与整体设计匹配
