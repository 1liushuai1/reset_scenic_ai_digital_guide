from rest_framework.permissions import BasePermission


class IsSuperUser(BasePermission):
    """
    自定义权限：仅允许超级用户访问
    """

    def has_permission(self, request, view):
        # 检查用户是否已认证且为超级用户
        return bool(request.user and request.user.is_authenticated and request.user.is_superuser)