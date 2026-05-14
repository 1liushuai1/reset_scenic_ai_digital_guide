from django.apps import AppConfig


class MyadminConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.myadmin'
    verbose_name = '管理后台'