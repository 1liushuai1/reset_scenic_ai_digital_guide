# apps/users/middlewares.py

from django.utils.deprecation import MiddlewareMixin
from rest_framework.authentication import get_authorization_header
from rest_framework import exceptions
import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.http.response import JsonResponse
from rest_framework.status import HTTP_403_FORBIDDEN
from jwt.exceptions import ExpiredSignatureError
from django.contrib.auth.models import AnonymousUser

TUser = get_user_model()

class LoginCheckMiddleware(MiddlewareMixin):
    keyword = "JWT"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 白名单：完全不用登录
        self.white_list = [
            '/api/users/login/',
            '/api/users/register/',
            '/api/chat/start/',  # 开始会话（GET）
            '/api/chat/',        # 发送消息（POST）
        ]

    def process_view(self, request, view_func, view_args, view_kwargs):
        # ————————————————————————————————————
        # 管理端 /admin/* 直接放行（走Django session）
        # ————————————————————————————————————
        if request.path.startswith('/admin/') or request.path in self.white_list:
            request.user = AnonymousUser()
            request.auth = None
            return None

        # ————————————————————————————————————
        # 新增：数字人配置读取接口（GET）放行，允许游客获取配置
        # ————————————————————————————————————
        if request.path.startswith('/api/myadmin/digital_human/') and request.method == 'GET':
            request.user = AnonymousUser()
            request.auth = None
            return None

        # ————————————————————————————————————
        # 其余请求均需验证 JWT
        # ————————————————————————————————————
        try:
            auth = get_authorization_header(request).split()

            if not auth or auth[0].lower() != self.keyword.lower().encode():
                raise exceptions.ValidationError("请传入JWT！")

            if len(auth) == 1:
                msg = "不可用的JWT请求头！"
                raise exceptions.AuthenticationFailed(msg)
            elif len(auth) > 2:
                msg = '不可用的JWT请求头！JWT Token中间不应该有空格！'
                raise exceptions.AuthenticationFailed(msg)

            try:
                jwt_token = auth[1]
                jwt_info = jwt.decode(jwt_token, settings.SECRET_KEY, algorithms='HS256')
                userid = jwt_info.get('userid')
                try:
                    user = TUser.objects.get(pk=userid)
                    request.user = user
                    request.auth = jwt_token
                except:
                    msg = '用户不存在！'
                    raise exceptions.AuthenticationFailed(msg)
            except ExpiredSignatureError:
                msg = "JWT Token已过期！"
                raise exceptions.AuthenticationFailed(msg)
        except Exception as e:
            print(e)
            return JsonResponse(data={"detail": "请先登录！"}, status=HTTP_403_FORBIDDEN)