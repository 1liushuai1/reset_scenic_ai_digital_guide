# apps/users/middlewares.py

from django.utils.deprecation import MiddlewareMixin
from rest_framework.authentication import get_authorization_header
from rest_framework import exceptions
import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.http.response import JsonResponse
from rest_framework.status import HTTP_403_FORBIDDEN
from django.contrib.auth.models import AnonymousUser

TUser = get_user_model()

class LoginCheckMiddleware(MiddlewareMixin):
    keyword = "JWT"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 完全免登录路径（注册/登录本身）
        self.white_list = [
            '/api/users/login/',
            '/api/users/register/',
            '/api/users/captcha/',
        ]
        # 游客可访问但登录用户优先识别身份的路径
        self.guest_allowed = [
            '/api/chat/start/',
            '/api/chat/stream/',
            '/api/chat/vision/',
            '/api/chat/history/',
            '/api/chat/feedback/',
            '/api/chat/sessions/',
            '/api/heatmap/checkin/',
            '/api/heatmap/checkins/public/',
            '/api/myadmin/notifications/latest/',
        ]

    def _try_authenticate(self, request):
        """尝试从请求头解析 JWT，成功返回 user，失败返回 None"""
        try:
            auth = get_authorization_header(request).split()
            if not auth or auth[0].lower() != self.keyword.lower().encode():
                return None
            if len(auth) != 2:
                return None
            jwt_token = auth[1]
            # 跳过 dummy token
            if jwt_token == b'dummy':
                return None
            jwt_info = jwt.decode(jwt_token, settings.SECRET_KEY, algorithms=['HS256'])
            userid = jwt_info.get('userid')
            return TUser.objects.get(pk=userid)
        except Exception:
            return None

    def process_view(self, request, view_func, view_args, view_kwargs):
        # ————————————————————————————————————
        # 静态 / 媒体文件直接放行，无需鉴权
        # ————————————————————————————————————
        if request.path.startswith(('/media/', '/static/', '/admin/')):
            request.user = AnonymousUser()
            request.auth = None
            return None

        # ————————————————————————————————————
        # 登录 / 注册 完全免鉴权
        # ————————————————————————————————————
        if request.path in self.white_list:
            request.user = AnonymousUser()
            request.auth = None
            return None

        # ————————————————————————————————————
        # 数字人配置读取接口（GET）放行，允许游客获取配置
        # ————————————————————————————————————
        if request.path.startswith('/api/myadmin/digital_human/') and request.method == 'GET':
            request.user = self._try_authenticate(request) or AnonymousUser()
            request.auth = None
            return None

        # ————————————————————————————————————
        # 游客可访问路径：优先识别登录用户，游客兜底
        # ————————————————————————————————————
        if request.path in self.guest_allowed:
            user = self._try_authenticate(request)
            request.user = user if user else AnonymousUser()
            request.auth = None
            return None

        # ————————————————————————————————————
        # 其余请求均需验证 JWT
        # ————————————————————————————————————
        try:
            user = self._try_authenticate(request)
            if not user:
                raise exceptions.AuthenticationFailed("请传入有效JWT！")
            request.user = user
            request.auth = None
        except exceptions.AuthenticationFailed:
            return JsonResponse(data={"detail": "请先登录！"}, status=HTTP_403_FORBIDDEN)
        except Exception:
            return JsonResponse(data={"detail": "请先登录！"}, status=HTTP_403_FORBIDDEN)