from datetime import timedelta
from math import radians, sin, cos, sqrt, atan2
import logging

import requests
from django.conf import settings
from django.utils import timezone
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from .models import HeatmapCheckin
from .serializers import HeatmapCheckinSerializer
from apps.myadmin.permissions import IsSuperUser

logger = logging.getLogger(__name__)


class CheckinRateThrottle(AnonRateThrottle):
    scope = 'checkin'


# ========== 灵山胜境景区 POI 坐标基准 ==========
SCENIC_SPOTS = [
    {'name': '景点1', 'lat': 31.4301, 'lng': 120.0966},
    {'name': '景点2', 'lat': 31.4287, 'lng': 120.0974},
    {'name': '景点3', 'lat': 31.4277, 'lng': 120.0980},
    {'name': '景点4', 'lat': 31.4261, 'lng': 120.0993},
    {'name': '景点5', 'lat': 31.4246, 'lng': 120.1002},
    {'name': '景点6', 'lat': 31.4283, 'lng': 120.1023},
    {'name': '景点7', 'lat': 31.4246, 'lng': 120.1030},
    {'name': '景点8', 'lat': 31.4212, 'lng': 120.1026},
    {'name': '景点9', 'lat': 31.4243, 'lng': 120.0963},
    {'name': '景点10', 'lat': 31.4272, 'lng': 120.1026},
    {'name': '景点11', 'lat': 31.4234, 'lng': 120.1011},
]

CLUSTER_RADIUS_KM = 0.3  # 签到算入景点范围的距离阈值


def haversine_km(lat1, lng1, lat2, lng2):
    """计算两个 GPS 坐标之间的球面距离（公里）"""
    r = 6371.0
    dlat = radians(lat2 - lat1)
    dlng = radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return r * 2 * atan2(sqrt(a), sqrt(1 - a))


def cluster_checkins_to_spots(checkins, spots=None, radius_km=None):
    """
    将签到点按距离分配到最近景点。
    返回按人数降序排列的景点列表 [{name, count, lat, lng}, ...]。
    """
    if spots is None:
        spots = SCENIC_SPOTS
    if radius_km is None:
        radius_km = CLUSTER_RADIUS_KM

    spot_counts = {s['name']: {'count': 0, 'lat': s['lat'], 'lng': s['lng']} for s in spots}

    for c in checkins:
        c_lat = c.latitude if hasattr(c, 'latitude') else c['latitude']
        c_lng = c.longitude if hasattr(c, 'longitude') else c['longitude']
        best_spot = None
        best_dist = float('inf')
        for s in spots:
            d = haversine_km(c_lat, c_lng, s['lat'], s['lng'])
            if d < best_dist:
                best_dist = d
                best_spot = s['name']
        if best_dist <= radius_km and best_spot:
            spot_counts[best_spot]['count'] += 1

    result = [{'name': k, **v} for k, v in spot_counts.items()]
    result.sort(key=lambda x: x['count'], reverse=True)
    return result


def _call_llm(prompt):
    """调用 Qwen-Plus 进行分析（非流式）"""
    api_key = getattr(settings, 'DEEPSEEK_API_KEY', '')
    if not api_key:
        logger.error('DEEPSEEK_API_KEY not configured, cannot call LLM')
        raise ValueError('DEEPSEEK_API_KEY 未配置')
    import os as _os
    url = _os.environ.get('LLM_API_BASE', 'https://api.deepseek.com/v1') + '/chat/completions'
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
    }
    data = {
        'model': _os.environ.get('LLM_MODEL', 'deepseek-v4-flash'),
        'messages': [
            {'role': 'system', 'content': '你是灵山胜境景区运营分析助手。用简洁专业的中文回答，不超过200字。'},
            {'role': 'user', 'content': prompt},
        ],
        'temperature': 0.4,
        'max_tokens': 300,
    }
    for attempt in range(3):
        try:
            resp = requests.post(url, headers=headers, json=data, timeout=30)
            resp.raise_for_status()
            return resp.json()['choices'][0]['message']['content'].strip()
        except Exception as e:
            logger.warning(f'_call_llm attempt {attempt + 1}/3 failed: {e}')
            if attempt == 2:
                raise e
    return None


class CheckinPagination(PageNumberPagination):
    page_size = 100
    page_size_query_param = 'page_size'
    max_page_size = 500


class CheckinCreateView(APIView):
    """用户上传位置签到（无需登录），自动去重 + 坐标校验"""
    permission_classes = [AllowAny]
    throttle_classes = [CheckinRateThrottle]

    def post(self, request):
        lat = request.data.get('latitude')
        lng = request.data.get('longitude')

        # 坐标校验
        if lat is None or lng is None:
            return Response({'error': '缺少 latitude 或 longitude'}, status=status.HTTP_400_BAD_REQUEST)
        try: lat, lng = float(lat), float(lng)
        except (TypeError, ValueError): return Response({'error': '坐标必须为数字'}, status=status.HTTP_400_BAD_REQUEST)
        if not (31.415 <= lat <= 31.435 and 120.088 <= lng <= 120.112):
            return Response({'error': f'坐标 ({lat}, {lng}) 超出灵山景区范围'}, status=status.HTTP_400_BAD_REQUEST)

        # 去重：同一坐标(±0.00001°) 1分钟内不重复写入
        one_minute_ago = timezone.now() - timedelta(minutes=1)
        recent = HeatmapCheckin.objects.filter(
            created_at__gte=one_minute_ago,
            latitude__gte=lat - 0.00001, latitude__lte=lat + 0.00001,
            longitude__gte=lng - 0.00001, longitude__lte=lng + 0.00001,
        )
        if recent.exists():
            return Response({'detail': '签到过于频繁，请稍后再试', 'duplicate': True}, status=status.HTTP_200_OK)

        serializer = HeatmapCheckinSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CheckinListView(APIView):
    """管理后台获取所有签到记录"""
    permission_classes = [IsAuthenticated, IsSuperUser]
    pagination_class = CheckinPagination

    def get(self, request):
        checkins = HeatmapCheckin.objects.all()
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(checkins, request)
        serializer = HeatmapCheckinSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class CheckinPublicListView(APIView):
    """公开接口：小程序端获取所有签到记录（无需超管权限）"""
    permission_classes = [AllowAny]
    pagination_class = CheckinPagination

    def get(self, request):
        checkins = HeatmapCheckin.objects.all()
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(checkins, request)
        serializer = HeatmapCheckinSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class CheckinClearView(APIView):
    """管理后台清空所有签到记录"""
    permission_classes = [IsAuthenticated, IsSuperUser]

    def delete(self, request):
        count, _ = HeatmapCheckin.objects.all().delete()
        return Response({'deleted': count}, status=status.HTTP_200_OK)


class CheckinBatchCreateView(APIView):
    """管理后台批量创建模拟签到点（上限200个）"""
    permission_classes = [IsAuthenticated, IsSuperUser]
    MAX_BATCH_SIZE = 200

    def post(self, request):
        points = request.data.get('points', [])
        if not points:
            return Response({'error': '请提供 points 数组'}, status=status.HTTP_400_BAD_REQUEST)
        if len(points) > self.MAX_BATCH_SIZE:
            return Response({'error': f'单次最多添加 {self.MAX_BATCH_SIZE} 个签到点'}, status=status.HTTP_400_BAD_REQUEST)
        created = 0
        ids = []
        for p in points:
            lat = p.get('lat') if p.get('lat') is not None else p.get('latitude')
            lng = p.get('lng') if p.get('lng') is not None else p.get('longitude')
            serializer = HeatmapCheckinSerializer(data={
                'latitude': lat,
                'longitude': lng,
            })
            if serializer.is_valid():
                obj = serializer.save()
                created += 1
                ids.append(obj.id)
        return Response({'created': created, 'ids': ids}, status=status.HTTP_201_CREATED)


class CheckinBatchUndoView(APIView):
    """管理后台撤销批量模拟签到（按 ID 列表删除）"""
    permission_classes = [IsAuthenticated, IsSuperUser]

    def post(self, request):
        ids = request.data.get('ids', [])
        if not ids:
            return Response({'error': '请提供 ids 数组'}, status=status.HTTP_400_BAD_REQUEST)
        count, _ = HeatmapCheckin.objects.filter(id__in=ids).delete()
        return Response({'deleted': count}, status=status.HTTP_200_OK)


class HeatmapAnalyzeView(APIView):
    """AI 人流分析：读取签到分布 + LLM 生成运营建议"""
    permission_classes = [IsAuthenticated, IsSuperUser]

    def post(self, request):
        try:
            now = timezone.now()
            hour_ago = now - timedelta(hours=1)
            two_hours_ago = now - timedelta(hours=2)

            # 当前窗口签到（最近1小时）
            recent = HeatmapCheckin.objects.filter(created_at__gte=hour_ago)
            # 上一窗口签到（1-2小时前）
            previous = HeatmapCheckin.objects.filter(
                created_at__gte=two_hours_ago,
                created_at__lt=hour_ago,
            )

            total_recent = recent.count()

            if total_recent == 0:
                return Response({
                    'analysis': '当前暂无签到数据（最近1小时内无签到记录），请稍后再试。',
                    'spots': [],
                    'total_checkins': 0,
                })

            # 聚类到景点
            current_spots = cluster_checkins_to_spots(recent)
            prev_spots = cluster_checkins_to_spots(previous)

            # 计算变化量
            prev_map = {s['name']: s['count'] for s in prev_spots}
            for s in current_spots:
                prev_count = prev_map.get(s['name'], 0)
                s['change'] = s['count'] - prev_count
                if prev_count > 0:
                    s['change_pct'] = round((s['change'] / prev_count) * 100, 1)
                else:
                    s['change_pct'] = None  # 上一时段无数据，百分比无意义

            # 构建 prompt
            def _format_change(s):
                if s['change'] == 0:
                    return '（持平）'
                sign = '+' if s['change'] >= 0 else ''
                pct_str = f'{sign}{s["change_pct"]}%' if s['change_pct'] is not None else '新增'
                return f'（{sign}{s["change"]}，{pct_str}）'

            spot_lines = '\n'.join([
                f"- {s['name']}：{s['count']}人{_format_change(s)}"
                for s in current_spots
            ])
            top_spot = current_spots[0] if current_spots else None

            prompt = (
                f"灵山胜境景区最近1小时签到数据（按距离聚类到景区主要景点）：\n"
                f"{spot_lines}\n\n"
                f"总签到 {total_recent} 人次。"
                f"请分析：哪些区域人流密集需要关注？"
                f"有无异常增长或减少的景点？给出1-2条具体的游客分流或管理建议。"
            )

            analysis = ''
            ai_error = None
            try:
                analysis = _call_llm(prompt)
            except Exception as e:
                ai_error = str(e)

            response_data = {
                'analysis': analysis or 'AI 分析暂时不可用，请稍后重试。',
                'spots': current_spots,
                'total_checkins': total_recent,
                'top_spot': top_spot['name'] if top_spot else None,
            }
            if ai_error:
                response_data['ai_error'] = ai_error

            return Response(response_data)

        except Exception as e:
            logger.error(f'HeatmapAnalyzeView failed: {e}')
            return Response({'error': '人流分析服务暂时不可用，请稍后重试'}, status=500)
