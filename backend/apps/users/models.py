import shortuuid
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.contrib.auth.hashers import make_password
from shortuuidfield import ShortUUIDField


class CustomUserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, realname, telephone, password, **extra_fields):
        if not telephone:
            raise ValueError("手机号必须设置！")

        user = self.model(
            realname=realname,
            telephone=telephone,
            **extra_fields
        )
        user.password = make_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, realname, telephone, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(realname, telephone, password, **extra_fields)

    def create_superuser(self, realname, telephone, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self._create_user(realname, telephone, password, **extra_fields)


class TUser(AbstractBaseUser, PermissionsMixin):
    uid = ShortUUIDField(primary_key=True)
    realname = models.CharField(max_length=150, verbose_name="真实姓名")
    telephone = models.CharField(max_length=20, unique=True, verbose_name="手机号")
    email = models.EmailField(blank=True, null=True, verbose_name="邮箱")

    # 👇 只加这3个实用字段
    avatar = models.ImageField(upload_to="avatars/", null=True, blank=True, verbose_name="头像")
    last_login_ip = models.CharField(max_length=50, null=True, blank=True, verbose_name="最后登录IP")
    last_active = models.DateTimeField(null=True, blank=True, verbose_name="最后活跃时间")

    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    date_joined = models.DateTimeField(auto_now_add=True)

    objects = CustomUserManager()

    USERNAME_FIELD = "telephone"
    REQUIRED_FIELDS = ["realname"]

    def get_full_name(self):
        return self.realname

    def get_short_name(self):
        return self.realname

    def __str__(self):
        return self.telephone