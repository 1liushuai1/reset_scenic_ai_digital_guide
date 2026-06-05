from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import HeatmapCheckin
from .serializers import HeatmapCheckinSerializer
from apps.myadmin.permissions import IsSuperUser


class CheckinCreateView(APIView):
    """用户上传位置签到（无需登录）"""
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = HeatmapCheckinSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CheckinListView(APIView):
    """管理后台获取所有签到记录"""
    permission_classes = [IsAuthenticated, IsSuperUser]

    def get(self, request):
        checkins = HeatmapCheckin.objects.all()
        serializer = HeatmapCheckinSerializer(checkins, many=True)
        return Response({
            'count': checkins.count(),
            'results': serializer.data,
        })


class CheckinPublicListView(APIView):
    """公开接口：小程序端获取所有签到记录（无需超管权限）"""
    permission_classes = [AllowAny]

    def get(self, request):
        checkins = HeatmapCheckin.objects.all()
        serializer = HeatmapCheckinSerializer(checkins, many=True)
        return Response({
            'count': checkins.count(),
            'results': serializer.data,
        })


class CheckinClearView(APIView):
    """管理后台清空所有签到记录"""
    permission_classes = [IsAuthenticated, IsSuperUser]

    def delete(self, request):
        count, _ = HeatmapCheckin.objects.all().delete()
        return Response({'deleted': count}, status=status.HTTP_200_OK)
