from django.shortcuts import render
from rest_framework.response import Response
from rest_framework.views import APIView
from .serializers import LoginSerializer, UserSerializer, RegisterSerializer, UserProfileSerializer
from datetime import datetime
from .authentications import generate_jwt
from rest_framework import response, status
from .serializers import ResetPwdSerializer
from .captcha import generate_captcha


class LoginView(APIView):
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data['user']
            user.last_login = datetime.now()
            user.save()
            token = generate_jwt(user)
            return Response({'token': token, 'user': UserSerializer(user).data})
        else:
            detail = list(serializer.errors.values())[0][0] if serializer.errors else "参数验证失败"
            return Response({"detail": detail}, status=status.HTTP_400_BAD_REQUEST)


class ResetPwdView(APIView):
    def post(self, request):
        from rest_framework.request import Request
        # request：是DRF封装的，rest_framework.request.Request
        # 这个对象是针对django的HttpRequest对象进行了封装
        serializer = ResetPwdSerializer(data=request.data,context={'request': request})#为什么需要传递context保证正常序列化？
        if serializer.is_valid():
            pwd1 = serializer.validated_data['pwd1']
            request.user.set_password(pwd1)
            request.user.save()
            return Response({"code":200})
        else:
            detail = list(serializer.errors.values())[0][0]
            return Response(data={"detail": detail}, status=status.HTTP_400_BAD_REQUEST)


class RegisterView(APIView):
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            token = generate_jwt(user)
            return Response({'token': token, 'user': UserSerializer(user).data})
        else:
            detail = list(serializer.errors.values())[0][0] if serializer.errors else "参数验证失败"
            return Response(data={"detail": detail}, status=status.HTTP_400_BAD_REQUEST)


from rest_framework.parsers import MultiPartParser, FormParser

class UserProfileView(APIView):
    parser_classes = (MultiPartParser, FormParser)

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def put(self, request):
        serializer = UserProfileSerializer(request.user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(UserSerializer(request.user).data)
        else:
            detail = list(serializer.errors.values())[0][0] if serializer.errors else "参数验证失败"
            return Response(data={"detail": detail}, status=status.HTTP_400_BAD_REQUEST)


class CaptchaView(APIView):
    """GET /api/users/captcha/ — 获取图片验证码"""
    def get(self, request):
        data = generate_captcha()
        return Response(data)


