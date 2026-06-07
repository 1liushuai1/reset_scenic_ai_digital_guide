from django.db import models
from shortuuidfield import ShortUUIDField


class HeatmapCheckin(models.Model):
    """用户位置签到记录"""
    id = ShortUUIDField(primary_key=True, editable=False)
    latitude = models.FloatField(verbose_name='纬度')
    longitude = models.FloatField(verbose_name='经度')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True, verbose_name='上报时间')

    class Meta:
        db_table = 'heatmap_checkin'
        ordering = ['-created_at']
        verbose_name = '热力图签到'
        verbose_name_plural = verbose_name
        app_label = 'heatmap'

    def __str__(self):
        return f'({self.latitude}, {self.longitude})'
