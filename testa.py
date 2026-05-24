#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
灵山胜境 & 拈花湾禅意小镇 RAG系统精度测试脚本
基于您提供的脚本提取，共96条测试数据
"""

import re
import json
import csv
from typing import Dict, List, Tuple, Optional
from difflib import SequenceMatcher

import requests


class LingShanRAGTest:
    """灵山胜境RAG系统测试类"""

    def __init__(self):
        self.test_data = self._build_test_data()
        self.total_questions = len(self.test_data)

    def _build_test_data(self) -> Dict[str, Dict]:
        """构建96条测试数据（以您脚本中的内容为准）"""
        return {
            # ==================== 第一类：灵山胜境基础信息（1-15）====================
            "1": {"question": "灵山胜境是国家几A级景区？",
                  "answer": "国家AAAAA级旅游景区",
                  "keywords": ["AAAAA", "5A", "五A", "国家5A级"],
                  "category": "基础信息"},
            "2": {"question": "灵山胜境的核心两大板块是什么？",
                  "answer": "灵山胜境和拈花湾禅意小镇",
                  "keywords": ["灵山胜境", "拈花湾", "两大板块", "佛教文化朝圣", "禅意休闲"],
                  "category": "基础信息"},
            "3": {"question": "灵山胜境位于哪个城市？",
                  "answer": "江苏省无锡市",
                  "keywords": ["无锡", "江苏", "无锡市"],
                  "category": "基础信息"},
            "4": {"question": "灵山胜境是什么类型的景区？",
                  "answer": "集佛教文化、自然景观、人文体验于一体的综合性景区",
                  "keywords": ["佛教文化", "自然景观", "人文体验", "综合性"],
                  "category": "基础信息"},
            "5": {"question": "灵山大照壁位于什么位置？",
                  "answer": "景区入口处，面朝太湖，背靠景区核心区域",
                  "keywords": ["入口", "太湖", "景区入口"],
                  "category": "基础信息"},
            "6": {"question": "灵山大照壁的尺寸是多少？",
                  "answer": "长39.8米，高7米",
                  "keywords": ["39.8", "7", "米", "长", "高"],
                  "category": "基础信息"},
            "7": {"question": "灵山大照壁被誉为华夏第一壁吗？",
                  "answer": "是，因其采用优质青石雕刻而成，造型恢弘大气",
                  "keywords": ["华夏第一壁", "是", "青石"],
                  "category": "基础信息"},
            "8": {"question": "灵山大照壁上的鎏金大字是谁题写的？",
                  "answer": "赵朴初先生",
                  "keywords": ["赵朴初", "题写", "鎏金"],
                  "category": "基础信息"},
            "9": {"question": "五明桥有几座石拱桥并列排布？",
                  "answer": "5座",
                  "keywords": ["5", "五", "座", "石拱桥"],
                  "category": "基础信息"},
            "10": {"question": "五明桥采用什么材质建造？",
                   "answer": "汉白玉",
                   "keywords": ["汉白玉", "石材", "白玉"],
                   "category": "基础信息"},
            "11": {"question": "五明桥代表什么含义？",
                   "answer": "代表佛教中的五种核心智慧：声明、因明、内明、医方明、工巧明",
                   "keywords": ["声明", "因明", "内明", "医方明", "工巧明", "五种", "智慧"],
                   "category": "基础信息"},
            "12": {"question": "佛足坛位于什么位置？",
                   "answer": "五明桥北侧，菩提大道起点",
                   "keywords": ["五明桥", "北侧", "菩提大道", "起点"],
                   "category": "基础信息"},
            "13": {"question": "佛足坛的佛足印尺寸是多少？",
                   "answer": "每只足印长1.2米，宽0.6米",
                   "keywords": ["1.2", "0.6", "米", "长", "宽"],
                   "category": "基础信息"},
            "14": {"question": "佛足坛采用什么材质铸造？",
                   "answer": "整块青铜",
                   "keywords": ["青铜", "铸造", "整块"],
                   "category": "基础信息"},
            "15": {"question": "佛足印足心刻有多少种吉祥图案？",
                   "answer": "32种",
                   "keywords": ["32", "种", "吉祥", "图案", "千辐轮相", "宝瓶鱼纹"],
                   "category": "基础信息"},

            # ==================== 第二类：灵山胜境核心景观（16-35）====================
            "16": {"question": "五智门的高度和宽度是多少？",
                   "answer": "高16.8米，宽35米",
                   "keywords": ["16.8", "35", "米", "高", "宽"],
                   "category": "核心景观"},
            "17": {"question": "五智门是什么造型？",
                   "answer": "五门六柱石牌坊造型",
                   "keywords": ["五门", "六柱", "石牌坊", "牌坊"],
                   "category": "核心景观"},
            "18": {"question": "五智门的六柱代表什么？",
                   "answer": "代表佛教六度波罗蜜：布施、持戒、忍辱、精进、禅定、般若",
                   "keywords": ["六度", "波罗蜜", "布施", "持戒", "忍辱", "精进", "禅定", "般若"],
                   "category": "核心景观"},
            "19": {"question": "五智门的五门象征什么？",
                   "answer": "象征五方五佛，代表佛教的全域覆盖与普度众生",
                   "keywords": ["五方五佛", "全域", "普度众生"],
                   "category": "核心景观"},
            "20": {"question": "菩提大道的长度和宽度是多少？",
                   "answer": "长约250米，宽约10米",
                   "keywords": ["250", "10", "米", "长", "宽", "菩提大道"],
                   "category": "核心景观"},
            "21": {"question": "菩提大道两侧种植的是什么树？",
                   "answer": "从印度引进的正宗菩提树",
                   "keywords": ["印度", "菩提树", "正宗"],
                   "category": "核心景观"},
            "22": {"question": "九龙灌浴的总高度是多少？",
                   "answer": "总高27.2米",
                   "keywords": ["27.2", "米", "九龙灌浴", "高"],
                   "category": "核心景观"},
            "23": {"question": "九龙灌浴的太子佛有多高多重？",
                   "answer": "高7.2米，重12吨",
                   "keywords": ["7.2", "12", "吨", "米", "太子佛"],
                   "category": "核心景观"},
            "24": {"question": "九龙灌浴的耗铜量是多少？",
                   "answer": "180吨",
                   "keywords": ["180", "吨", "耗铜", "铜"],
                   "category": "核心景观"},
            "25": {"question": "九龙灌浴的背景音乐叫什么？",
                   "answer": "《佛之诞》",
                   "keywords": ["佛之诞", "背景音乐", "音乐"],
                   "category": "核心景观"},
            "26": {"question": "九龙灌浴平日演出时间是几点？",
                   "answer": "10:00、11:30、13:30、15:00",
                   "keywords": ["10:00", "11:30", "13:30", "15:00", "演出", "时间"],
                   "category": "核心景观"},
            "27": {"question": "九龙灌浴周末及节假日有增加场次吗？",
                   "answer": "有，会增加演出场次，具体以景区广播通知为准",
                   "keywords": ["增加", "场次", "周末", "节假日", "广播"],
                   "category": "核心景观"},
            "28": {"question": "九龙灌浴每场演出时长多久？",
                   "answer": "约15分钟，建议提前10分钟到场占位。",
                   "keywords": ["15", "分钟", "时长"],
                   "category": "核心景观"},
            "29": {"question": "降魔浮雕的尺寸是多少？",
                   "answer": "长26米，高4.6米",
                   "keywords": ["26", "4.6", "米", "降魔浮雕"],
                   "category": "核心景观"},
            "30": {"question": "降魔浮雕采用什么材质？",
                   "answer": "整块优质花岗岩",
                   "keywords": ["花岗岩", "整块", "优质"],
                   "category": "核心景观"},
            "31": {"question": "降魔浮雕表现的是什么故事？",
                   "answer": "佛陀在菩提树下静坐修行，战胜魔王波旬各种诱惑与威胁，最终觉悟成佛的故事",
                   "keywords": ["佛陀", "菩提树", "魔王", "波旬", "降魔", "成佛", "觉悟"],
                   "category": "核心景观"},
            "32": {"question": "阿育王柱的通高和直径是多少？",
                   "answer": "通高16.9米，直径1.8米",
                   "keywords": ["16.9", "1.8", "米", "阿育王柱", "直径"],
                   "category": "核心景观"},
            "33": {"question": "阿育王柱的总重量是多少？",
                   "answer": "180吨",
                   "keywords": ["180", "吨", "重量"],
                   "category": "核心景观"},
            "34": {"question": "阿育王柱采用什么材质？",
                   "answer": "整块优质花岗岩一次性雕刻而成",
                   "keywords": ["花岗岩", "整块", "一次性雕刻"],
                   "category": "核心景观"},
            "35": {"question": "百子戏弥勒雕塑的尺寸是多少？",
                   "answer": "高3米，宽7.8米，总重量9吨",
                   "keywords": ["3", "7.8", "9", "米", "吨", "百子戏弥勒"],
                   "category": "核心景观"},

            # ==================== 第三类：百子戏弥勒与祥符禅寺（36-45）====================
            "36": {"question": "百子戏弥勒雕塑的寓意是什么？",
                   "answer": "多子多福、家庭和睦、子孙满堂",
                   "keywords": ["多子多福", "家庭和睦", "子孙满堂", "寓意"],
                   "category": "祥符禅寺"},
            "37": {"question": "百子戏弥勒雕塑中弥勒佛是什么姿态？",
                   "answer": "卧姿，袒胸露腹、笑容满面",
                   "keywords": ["卧姿", "袒胸露腹", "笑容", "弥勒"],
                   "category": "祥符禅寺"},
            "38": {"question": "祥符禅寺始建于哪个朝代？",
                   "answer": "唐代贞观年间",
                   "keywords": ["唐代", "贞观", "唐朝", "始建于"],
                   "category": "祥符禅寺"},
            "39": {"question": "祥符禅寺由谁开坛讲经？",
                   "answer": "玄奘法师的弟子窥基大师",
                   "keywords": ["玄奘", "窥基", "弟子", "讲经"],
                   "category": "祥符禅寺"},
            "40": {"question": "祥符禅寺占地多少？",
                   "answer": "约30亩",
                   "keywords": ["30", "亩", "占地"],
                   "category": "祥符禅寺"},
            "41": {"question": "祥符禅寺采用什么建筑风格？",
                   "answer": "仿唐重檐歇山式建筑风格",
                   "keywords": ["仿唐", "重檐", "歇山", "建筑风格"],
                   "category": "祥符禅寺"},
            "42": {"question": "祥符禅寺钟楼悬挂的钟多重？",
                   "answer": "12.8吨，名为祥符禅钟",
                   "keywords": ["12.8", "吨", "祥符禅钟", "钟楼"],
                   "category": "祥符禅寺"},
            "43": {"question": "祥符禅寺内的六角井有何典故？",
                   "answer": "唐代名泉，曾被茶圣陆羽品鉴，列为江南名泉之一",
                   "keywords": ["六角井", "陆羽", "茶圣", "名泉", "唐代"],
                   "category": "祥符禅寺"},
            "44": {"question": "祥符禅寺的千年古银杏树龄多少？",
                   "answer": "超过千年",
                   "keywords": ["千年", "银杏", "树龄"],
                   "category": "祥符禅寺"},
            "45": {"question": "祥符禅寺北宋年间正式更名为？",
                   "answer": "祥符禅寺",
                   "keywords": ["北宋", "更名", "祥符"],
                   "category": "祥符禅寺"},

            # ==================== 第四类：灵山大佛（46-53）====================
            "46": {"question": "灵山大佛的佛像高度是多少？",
                   "answer": "88米（主体高度79米+莲花瓣高度9米）",
                   "keywords": ["88", "79", "9", "米", "灵山大佛"],
                   "category": "灵山大佛"},
            "47": {"question": "灵山大佛含台基的总高度是多少？",
                   "answer": "101.5米",
                   "keywords": ["101.5", "米", "台基", "总高"],
                   "category": "灵山大佛"},
            "48": {"question": "灵山大佛的耗铜量是多少？",
                   "answer": "725吨",
                   "keywords": ["725", "吨", "耗铜"],
                   "category": "灵山大佛"},
            "49": {"question": "灵山大佛由多少块铸铜面板拼接而成？",
                   "answer": "2000块",
                   "keywords": ["2000", "块", "铸铜", "面板"],
                   "category": "灵山大佛"},
            "50": {"question": "灵山大佛矗立在哪个位置？",
                   "answer": "祥符禅寺北侧，秦履峰南侧，景区最高处",
                   "keywords": ["祥符禅寺", "北侧", "秦履峰", "最高处"],
                   "category": "灵山大佛"},
            "51": {"question": "灵山大佛可以俯瞰什么景观？",
                   "answer": "整个景区及太湖风光",
                   "keywords": ["俯瞰", "景区", "太湖", "风光"],
                   "category": "灵山大佛"},
            "52": {"question": "灵山大佛的佛脚平台可以做什么？",
                   "answer": "抱佛脚祈福",
                   "keywords": ["抱佛脚", "祈福", "佛脚平台"],
                   "category": "灵山大佛"},
            "53": {"question": "灵山大佛与祥符禅寺的位置关系？",
                   "answer": "灵山大佛在祥符禅寺北侧",
                   "keywords": ["祥符禅寺", "北侧"],
                   "category": "灵山大佛"},

            # ==================== 第五类：佛教文化博览馆（56-65）====================
            "56": {"question": "佛教文化博览馆位于哪里？",
                   "answer": "灵山大佛座基内",
                   "keywords": ["灵山大佛", "座基", "内", "博览馆"],
                   "category": "博览馆"},
            "57": {"question": "佛教文化博览馆的总建筑面积是多少？",
                   "answer": "10000平方米",
                   "keywords": ["10000", "平方米", "面积", "建筑"],
                   "category": "博览馆"},
            "58": {"question": "佛教文化博览馆有几层结构？",
                   "answer": "三层",
                   "keywords": ["三", "层", "结构"],
                   "category": "博览馆"},
            "59": {"question": "佛教文化博览馆一层展示什么？",
                   "answer": "五方五佛与佛教四大名山文化",
                   "keywords": ["五方五佛", "四大名山", "一层"],
                   "category": "博览馆"},
            "60": {"question": "佛教文化博览馆二层介绍什么？",
                   "answer": "世界佛教发展史",
                   "keywords": ["世界", "佛教", "发展史", "二层"],
                   "category": "博览馆"},
            "61": {"question": "佛教文化博览馆三层叫什么？",
                   "answer": "万佛殿",
                   "keywords": ["万佛殿", "三层"],
                   "category": "博览馆"},
            "62": {"question": "万佛殿内供奉着多少尊小佛像？",
                   "answer": "9999尊",
                   "keywords": ["9999", "尊", "小佛像", "万佛殿"],
                   "category": "博览馆"},
            "63": {"question": "万佛殿与室外什么形成万佛朝宗格局？",
                   "answer": "与室外灵山大佛形成上下呼应、万佛朝宗的格局",
                   "keywords": ["灵山大佛", "万佛朝宗", "上下呼应"],
                   "category": "博览馆"},
            "64": {"question": "佛教文化博览馆的开放时间？",
                   "answer": "8:00-17:00，冬季闭馆时间提前至16:30",
                   "keywords": ["8:00", "17:00", "16:30", "开放", "冬季"],
                   "category": "博览馆"},
            "65": {"question": "佛教文化博览馆的免费讲解服务时段是？",
                   "answer": "9:30、11:00、14:30、16:00",
                   "keywords": ["9:30", "11:00", "14:30", "16:00", "免费讲解", "时段"],
                   "category": "博览馆"},

            # ==================== 第六类：灵山梵宫（66-75）====================
            "66": {"question": "灵山梵宫的建筑面积是多少？",
                   "answer": "72000平方米",
                   "keywords": ["72000", "平方米", "梵宫", "面积"],
                   "category": "灵山梵宫"},
            "67": {"question": "灵山梵宫的最高处是多少米？",
                   "answer": "66.5米",
                   "keywords": ["66.5", "米", "最高", "梵宫"],
                   "category": "灵山梵宫"},
            "68": {"question": "灵山梵宫位于什么位置？",
                   "answer": "灵山胜境西侧，香水海之畔",
                   "keywords": ["西侧", "香水海", "之畔", "梵宫位置"],
                   "category": "灵山梵宫"},
            "69": {"question": "灵山梵宫获得什么建筑奖项？",
                   "answer": "中国建筑工程最高奖——鲁班奖",
                   "keywords": ["鲁班奖", "建筑工程", "最高奖"],
                   "category": "灵山梵宫"},
            "70": {"question": "灵山梵宫被誉为东方卢浮宫吗？",
                   "answer": "是，因其极致的艺术价值与恢弘的建筑规模",
                   "keywords": ["东方卢浮宫", "艺术价值", "建筑规模"],
                   "category": "灵山梵宫"},
            "71": {"question": "灵山梵宫是世界佛教论坛的会址吗？",
                   "answer": "是，第二、四届世界佛教论坛的永久会址",
                   "keywords": ["世界佛教论坛", "第二届", "第四届", "永久会址"],
                   "category": "灵山梵宫"},
            "72": {"question": "《灵山吉祥颂》的演出时间是？",
                   "answer": "10:35、11:30、14:00、16:00",
                   "keywords": ["10:35", "11:30", "14:00", "16:00", "吉祥颂", "演出"],
                   "category": "灵山梵宫"},
            "73": {"question": "《灵山吉祥颂》每场时长多久？",
                   "answer": "约20分钟",
                   "keywords": ["20", "分钟", "时长", "吉祥颂"],
                   "category": "灵山梵宫"},
            "74": {"question": "灵山梵宫的星空穹顶有多高？",
                   "answer": "28米",
                   "keywords": ["28", "米", "星空穹顶", "穹顶"],
                   "category": "灵山梵宫"},
            "75": {"question": "灵山梵宫最大的琉璃艺术作品叫什么？",
                   "answer": "《华藏世界》，宽8米、高10米",
                   "keywords": ["华藏世界", "琉璃", "8米", "10米"],
                   "category": "灵山梵宫"},

            # ==================== 第七类：五印坛城与曼飞龙塔（76-85）====================
            "76": {"question": "五印坛城位于什么位置？",
                   "answer": "香水海中央的独立圆岛上",
                   "keywords": ["香水海", "中央", "独立圆岛", "五印坛城"],
                   "category": "五印坛城"},
            "77": {"question": "五印坛城的建筑风格是什么？",
                   "answer": "藏式碉楼建筑风格（白墙红边金顶）",
                   "keywords": ["藏式", "碉楼", "白墙红边金顶", "建筑风格"],
                   "category": "五印坛城"},
            "78": {"question": "五印坛城被称为什么？",
                   "answer": "小布达拉宫",
                   "keywords": ["小布达拉宫", "别称"],
                   "category": "五印坛城"},
            "79": {"question": "五印坛城有多少层？",
                   "answer": "五层重檐楼宇，总高约30米",
                   "keywords": ["五层", "重檐", "30米", "层数"],
                   "category": "五印坛城"},
            "80": {"question": "五印坛城四门的四尊瑞兽是什么？",
                   "answer": "马宝、孔雀、共命鸟、象宝",
                   "keywords": ["马宝", "孔雀", "共命鸟", "象宝", "瑞兽"],
                   "category": "五印坛城"},
            "81": {"question": "五印坛城的转经筒有多少个？",
                   "answer": "108个纯铜转经筒",
                   "keywords": ["108", "转经筒", "纯铜"],
                   "category": "五印坛城"},
            "82": {"question": "曼飞龙塔的主塔高度是多少？",
                   "answer": "16.9米",
                   "keywords": ["16.9", "米", "曼飞龙塔", "主塔"],
                   "category": "曼飞龙塔"},
            "83": {"question": "曼飞龙塔代表哪个佛教语系？",
                   "answer": "南传佛教",
                   "keywords": ["南传佛教", "语系"],
                   "category": "曼飞龙塔"},
            "84": {"question": "曼飞龙塔的九塔组合象征着什么？",
                   "answer": "南传佛教的九种智慧，也代表佛陀的九种功德",
                   "keywords": ["九种智慧", "九种功德", "九塔", "象征"],
                   "category": "曼飞龙塔"},
            "85": {"question": "曼飞龙塔复刻自哪里？",
                   "answer": "云南西双版纳景洪市的曼飞龙白塔",
                   "keywords": ["云南", "西双版纳", "景洪", "曼飞龙白塔"],
                   "category": "曼飞龙塔"},

            # ==================== 第八类：无尽意斋与综合（86-95，缺少92/94）====================
            "86": {"question": "无尽意斋是为纪念谁而建的？",
                   "answer": "赵朴初先生",
                   "keywords": ["赵朴初", "纪念", "无尽意斋"],
                   "category": "无尽意斋"},
            "87": {"question": "无尽意斋的无尽意取自哪里？",
                   "answer": "取自佛教经典《无尽意菩萨经》",
                   "keywords": ["无尽意菩萨经", "佛教经典", "取自"],
                   "category": "无尽意斋"},
            "88": {"question": "无尽意斋采用什么建筑风格？",
                   "answer": "北京四合院风格建筑",
                   "keywords": ["四合院", "北京", "建筑风格"],
                   "category": "无尽意斋"},
            "89": {"question": "无尽意斋占地多少？",
                   "answer": "600平方米",
                   "keywords": ["600", "平方米", "占地"],
                   "category": "无尽意斋"},
            "90": {"question": "灵山胜境的中轴线主要景观有哪些？",
                   "answer": "大照壁→五明桥→佛足坛→五智门→菩提大道→九龙灌浴→降魔浮雕→阿育王柱→祥符禅寺，百子戏弥勒，→灵山大佛",
                   "keywords": ["大照壁", "五明桥", "佛足坛", "五智门", "菩提大道", "九龙灌浴", "降魔浮雕", "阿育王柱", "祥符禅寺", "百子戏弥勒", "灵山大佛", "中轴线"],
                   "category": "综合"},
            "91": {"question": "佛教三大语系建筑在灵山胜境分别是什么？",
                   "answer": "汉传佛教（灵山梵宫）、藏传佛教（五印坛城）、南传佛教（曼飞龙塔）",
                   "keywords": ["汉传佛教", "藏传佛教", "南传佛教", "灵山梵宫", "五印坛城", "曼飞龙塔", "三大语系"],
                   "category": "综合"},
            "93": {"question": "佛足所至，即为佛地这句话的来源？",
                   "answer": "佛祖涅槃前嘱托弟子",
                   "keywords": ["佛足所至", "即为佛地", "佛祖", "涅槃", "嘱托"],
                   "category": "综合"},
            "95": {"question": "降魔浮雕中魔王波旬用什么诱惑佛陀？",
                   "answer": "美色、财富、武力等各种方式",
                   "keywords": ["魔王波旬", "美色", "财富", "武力", "诱惑"],
                   "category": "综合"},

            # ==================== 第九类：拈花湾禅意小镇（96-100）====================
            "96": {"question": "拈花广场的拈花微笑雕塑高度是多少？",
                   "answer": "12米",
                   "keywords": ["12", "米", "拈花微笑", "雕塑", "拈花广场"],
                   "category": "拈花湾"},
            "97": {"question": "拈花微笑源自什么典故？",
                   "answer": "源自佛教迦叶拈花、佛陀微笑的典故，象征顿悟成佛的禅理",
                   "keywords": ["迦叶拈花", "佛陀微笑", "顿悟", "成佛", "典故"],
                   "category": "拈花湾"},
            "98": {"question": "拈花广场的占地面积是多少？",
                   "answer": "约8000平方米",
                   "keywords": ["8000", "平方米", "占地面积", "拈花广场"],
                   "category": "拈花湾"},
            "99": {"question": "梵天花海的总占地面积是多少？",
                   "answer": "约30000平方米",
                   "keywords": ["30000", "平方米", "梵天花海", "面积"],
                   "category": "拈花湾"},
            "100": {"question": "梵天花海种植了哪些花卉？",
                    "answer": "格桑花、波斯菊、硫华菊、百日草等",
                    "keywords": ["格桑花", "波斯菊", "硫华菊", "百日草", "花卉"],
                    "category": "拈花湾"},
        }

    def get_all_questions(self) -> List[str]:
        """获取所有测试问题"""
        return [item["question"] for item in self.test_data.values()]

    def get_answer(self, question: str) -> Optional[str]:
        """根据问题获取标准答案"""
        for item in self.test_data.values():
            if item["question"] == question:
                return item["answer"]
        return None

    def calculate_similarity(self, response: str, expected: str) -> float:
        """计算回答与标准答案的相似度"""
        response_clean = response.lower().strip()
        expected_clean = expected.lower().strip()
        similarity = SequenceMatcher(None, response_clean, expected_clean).ratio()
        return similarity

    def keyword_match(self, response: str, keywords: List[str]) -> Tuple[bool, List[str]]:
        """检查回答是否包含关键词"""
        response_lower = response.lower()
        matched_keywords = [kw for kw in keywords if kw.lower() in response_lower]
        return len(matched_keywords) > 0, matched_keywords

    def evaluate_response(self, question: str, rag_response: str) -> Dict:
        """评估RAG系统回答的准确性"""
        test_item = None
        for item in self.test_data.values():
            if item["question"] == question:
                test_item = item
                break

        if not test_item:
            return {
                "question": question,
                "error": "未找到对应的测试问题",
                "score": 0.0,
                "passed": False
            }

        expected = test_item["answer"]
        keywords = test_item["keywords"]

        similarity = self.calculate_similarity(rag_response, expected)
        keyword_matched, matched_keywords = self.keyword_match(rag_response, keywords)

        keyword_score = 1.0 if keyword_matched else 0.0
        if keywords and matched_keywords:
            keyword_score = len(matched_keywords) / len(keywords)

        final_score = similarity * 0.6 + keyword_score * 0.4
        passed = final_score >= 0.6

        return {
            "question": question,
            "category": test_item["category"],
            "expected_answer": expected,
            "rag_response": rag_response,
            "similarity": round(similarity, 4),
            "keyword_match_rate": round(keyword_score, 4),
            "matched_keywords": matched_keywords,
            "total_keywords": len(keywords),
            "final_score": round(final_score, 4),
            "passed": passed
        }

    def run_full_test(self, rag_response_func) -> Dict:
        """运行完整测试"""
        results = []
        passed_count = 0
        category_stats = {}

        for idx, item in enumerate(self.test_data.values(), 1):
            question = item["question"]
            try:
                rag_response = rag_response_func(question)
                evaluation = self.evaluate_response(question, rag_response)
                results.append(evaluation)

                if evaluation["passed"]:
                    passed_count += 1

                category = evaluation["category"]
                if category not in category_stats:
                    category_stats[category] = {"total": 0, "passed": 0, "scores": []}
                category_stats[category]["total"] += 1
                if evaluation["passed"]:
                    category_stats[category]["passed"] += 1
                category_stats[category]["scores"].append(evaluation["final_score"])

            except Exception as e:
                results.append({
                    "question": question,
                    "error": str(e),
                    "passed": False
                })

        avg_score = sum(r.get("final_score", 0) for r in results if "final_score" in r) / len([r for r in results if "final_score" in r]) if results else 0

        for cat in category_stats:
            category_stats[cat]["avg_score"] = round(sum(category_stats[cat]["scores"]) / len(category_stats[cat]["scores"]), 4)
            category_stats[cat]["pass_rate"] = round(category_stats[cat]["passed"] / category_stats[cat]["total"] * 100, 2)

        return {
            "total_questions": self.total_questions,
            "passed_count": passed_count,
            "failed_count": self.total_questions - passed_count,
            "pass_rate": round(passed_count / self.total_questions * 100, 2),
            "avg_score": round(avg_score, 4),
            "category_stats": category_stats,
            "results": results
        }

    def print_report(self, test_result: Dict):
        """打印测试报告"""
        print("=" * 80)
        print("灵山胜境 & 拈花湾禅意小镇 RAG系统精度测试报告")
        print("=" * 80)
        print(f"总问题数: {test_result['total_questions']}")
        print(f"通过数: {test_result['passed_count']}")
        print(f"失败数: {test_result['failed_count']}")
        print(f"通过率: {test_result['pass_rate']}%")
        print(f"平均分: {test_result['avg_score']}")
        print("-" * 80)
        print("分类统计:")
        print("-" * 80)
        for category, stats in test_result["category_stats"].items():
            print(f"  {category}: 总数={stats['total']}, 通过={stats['passed']}, 通过率={stats['pass_rate']}%, 平均分={stats['avg_score']}")
        print("-" * 80)

        failed_results = [r for r in test_result["results"] if not r.get("passed", False)]
        if failed_results:
            print("失败的测试用例:")
            print("-" * 80)
            for r in failed_results[:20]:
                print(f"问题: {r['question']}")
                print(f"  期望: {r.get('expected_answer', 'N/A')}")
                print(f"  实际: {r.get('rag_response', r.get('error', 'N/A'))}")
                print(f"  得分: {r.get('final_score', 0)}")
                print()

    def export_to_json(self, test_result: Dict, filepath: str = "rag_test_result.json"):
        """导出测试结果为JSON文件"""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(test_result, f, ensure_ascii=False, indent=2)
        print(f"测试结果已导出到 {filepath}")

    def export_to_csv(self, test_result: Dict, filepath: str = "rag_test_result.csv"):
        """导出测试结果为CSV文件"""
        with open(filepath, 'w', encoding='utf-8-sig', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(["序号", "分类", "问题", "期望答案", "实际回答", "相似度", "关键词匹配率", "最终得分", "是否通过"])
            for idx, r in enumerate(test_result["results"], 1):
                writer.writerow([
                    idx,
                    r.get("category", ""),
                    r.get("question", ""),
                    r.get("expected_answer", ""),
                    r.get("rag_response", r.get("error", "")),
                    r.get("similarity", ""),
                    r.get("keyword_match_rate", ""),
                    r.get("final_score", ""),
                    "通过" if r.get("passed") else "失败"
                ])
        print(f"测试结果已导出到 {filepath}")


# ==================== 使用示例 ====================
if __name__ == "__main__":
    tester = LingShanRAGTest()

    API_BASE = "http://127.0.0.1:8000"
    API_CHAT_URL = f"{API_BASE}/api/chat/"
    API_START_URL = f"{API_BASE}/api/chat/start/"

    print("正在创建测试会话...")
    try:
        start_resp = requests.post(API_START_URL, timeout=10)
        start_resp.raise_for_status()
        SESSION_ID = start_resp.json().get("session_id")
        if not SESSION_ID:
            print