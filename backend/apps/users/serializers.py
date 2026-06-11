from rest_framework import serializers
from apps.users.models import TUser
from rest_framework import exceptions
from .captcha import verify_captcha
"""
    序列化器作用：“把前端传入的原始数据（如 JSON）校验 / 转换后给后端用”，也 “把后端的模型实例（如 OAUser 对象）转换为前端能识别的格式（如 JSON）”。
    这里是反序列化（校验），作用：前端→后端：校验 / 清洗前端提交的数据
"""
class LoginSerializer(serializers.Serializer):
    telephone = serializers.CharField(required=True)
    password = serializers.CharField(max_length=20, min_length=6)
    captcha_key = serializers.CharField(required=True, label="验证码标识")
    captcha_code = serializers.CharField(required=True, max_length=6, label="验证码")

    def validate(self, attrs):
        # 先校验验证码，防止自动化脚本在失败前就消耗登录尝试
        if not verify_captcha(attrs.get('captcha_key'), attrs.get('captcha_code')):
            raise serializers.ValidationError('验证码错误或已失效')

        telephone = attrs.get('telephone')
        password = attrs.get('password')

        if telephone and password:
            user = TUser.objects.filter(telephone=telephone).first()
            if not user or not user.check_password(password):
                raise serializers.ValidationError('手机号或密码错误')
            attrs['user'] = user
        else:
            raise serializers.ValidationError('请传入手机号和密码')
        return attrs




class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = TUser
        exclude = ('password','groups','user_permissions')


class ResetPwdSerializer(serializers.Serializer):
    oldpwd = serializers.CharField(max_length=20,min_length=6)
    pwd1 = serializers.CharField(max_length=20, min_length=6)
    pwd2 = serializers.CharField(max_length=20, min_length=6)

    def validate(self,attrs):
        oldpwd = attrs['oldpwd']
        pwd1 = attrs['pwd1']
        pwd2 = attrs['pwd2']

        user = self.context['request'].user

        if not user.check_password(oldpwd):
            raise exceptions.ValidationError("旧密码错误!")
        if pwd1 != pwd2:
            raise exceptions.ValidationError("两次密码不一致！")

        return attrs


class RegisterSerializer(serializers.Serializer):
    realname = serializers.CharField(max_length=150, required=True, label="真实姓名")
    telephone = serializers.CharField(max_length=20, required=True, label="手机号")
    password = serializers.CharField(max_length=20, min_length=6, write_only=True, label="密码")
    password2 = serializers.CharField(max_length=20, min_length=6, write_only=True, label="确认密码")
    captcha_key = serializers.CharField(required=True, label="验证码标识")
    captcha_code = serializers.CharField(required=True, max_length=6, label="验证码")

    def validate_telephone(self, value):
        if TUser.objects.filter(telephone=value).exists():
            raise serializers.ValidationError("手机号已被注册")
        return value

    def validate(self, attrs):
        # 先校验验证码
        if not verify_captcha(attrs.get('captcha_key'), attrs.get('captcha_code')):
            raise serializers.ValidationError('验证码错误或已失效')
        password = attrs.get('password')
        password2 = attrs.get('password2')
        if password != password2:
            raise serializers.ValidationError("两次密码不一致")
        return attrs

    def create(self, validated_data):
        user = TUser.objects.create_user(
            realname=validated_data['realname'],
            telephone=validated_data['telephone'],
            password=validated_data['password']
        )
        return user


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = TUser
        fields = ('realname', 'email', 'avatar')

    def validate_avatar(self, value):
        # 限制文件大小 ≤ 5MB
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("头像文件不能超过 5MB")
        return value
