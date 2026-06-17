from django.db import models
import shortuuid
from django.conf import settings
from django.utils import timezone


class Session(models.Model):
    """用户对话会话模型"""

    STATUS_CHOICES = [
        ('active', '活跃'),
        ('ended', '已结束'),
    ]

    id = models.CharField(
        primary_key=True,
        max_length=32,
        default=shortuuid.uuid,
        editable=False,
        verbose_name='会话ID'
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sessions',
        verbose_name='用户',
        db_index=True,
        #确保匿名用户访问
        null=True,
        blank=True
    )

    scenic_spot_id = models.CharField(
        max_length=32,
        blank=True,
        null=True,
        verbose_name='景区ID'
    )

    digital_human_id = models.CharField(
        max_length=32,
        blank=True,
        null=True,
        verbose_name='数字人配置ID'
    )

    start_time = models.DateTimeField(
        auto_now_add=True,
        verbose_name='开始时间',
        db_index=True
    )

    end_time = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='结束时间'
    )

    last_active = models.DateTimeField(
        default=timezone.now,
        verbose_name='最后活跃时间',
        db_index=True,
        help_text='最后一条交互消息的时间，用于超时判断'
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='active',
        verbose_name='状态',
        db_index=True
    )

    class Meta:
        db_table = 'chat_session'
        verbose_name = '对话会话'
        verbose_name_plural = '对话会话'
        ordering = ['-start_time']
        indexes = [
            # 用户+状态的复合索引，用于查询用户的活跃会话
            models.Index(fields=['user', 'status'], name='idx_user_status'),
            # 开始时间的倒序索引，用于按时间排序
            models.Index(fields=['-start_time'], name='idx_start_time_desc'),
        ]

    def __str__(self):
        user_info = f'{self.user.telephone}' if self.user else '游客'
        return f'{user_info} - {self.status} ({self.start_time})'

    def end_session(self):
        """结束会话"""
        self.status = 'ended'
        self.end_time = timezone.now()
        self.save()


class Interaction(models.Model):
    """单次交互记录模型"""

    INPUT_TYPE_CHOICES = [
        ('text', '文本'),
        ('voice', '语音'),
        ('vision', '图片'),
    ]

    id = models.CharField(
        primary_key=True,
        max_length=32,
        default=shortuuid.uuid,
        editable=False,
        verbose_name='交互ID'
    )

    session = models.ForeignKey(
        Session,
        on_delete=models.CASCADE,
        related_name='interactions',
        verbose_name='所属会话',
        db_index=True
    )

    input_type = models.CharField(
        max_length=10,
        choices=INPUT_TYPE_CHOICES,
        default='text',
        verbose_name='输入类型'
    )

    input_content = models.TextField(
        verbose_name='输入内容'
    )

    output_text = models.TextField(
        verbose_name='输出文本'
    )

    output_audio_url = models.URLField(
        max_length=255,
        null=True,
        blank=True,
        verbose_name='音频输出URL'
    )

    emotion_label = models.CharField(
        max_length=20,
        null=True,
        blank=True,
        verbose_name='情感标签'
    )

    feedback = models.CharField(
        max_length=10,
        null=True,
        blank=True,
        choices=[('like', 'like'), ('dislike', 'dislike')],
        verbose_name='用户反馈'
    )

    latency_ms = models.IntegerField(
        null=True,
        blank=True,
        verbose_name='延迟(毫秒)'
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间',
        db_index=True
    )

    class Meta:
        db_table = 'chat_interaction'
        verbose_name = '交互记录'
        verbose_name_plural = '交互记录'
        ordering = ['created_at']
        indexes = [
            # 会话+时间的复合索引，用于查询会话内的交互记录
            models.Index(fields=['session', 'created_at'], name='idx_session_created'),
            # 创建时间的倒序索引，用于按时间排序
            models.Index(fields=['-created_at'], name='idx_created_at_desc'),
            # 情感标签索引，用于分析情感分布
            models.Index(fields=['emotion_label'], name='idx_emotion_label'),
        ]

    def __str__(self):
        return f'{self.session_id} - {self.input_type} ({self.created_at})'

    @property
    def user(self):
        """快速访问用户"""
        return self.session.user

    @property
    def duration_seconds(self):
        """计算交互时长（秒）"""
        if self.latency_ms:
            return self.latency_ms / 1000.0
        return None


class TextFeedback(models.Model):
    """用户文字反馈模型（建议/意见）"""

    id = models.CharField(
        primary_key=True,
        max_length=32,
        default=shortuuid.uuid,
        editable=False,
        verbose_name='反馈ID'
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='text_feedbacks',
        verbose_name='用户',
        db_index=True,
        null=True,
        blank=True
    )

    content = models.TextField(
        verbose_name='反馈内容'
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间',
        db_index=True
    )

    class Meta:
        db_table = 'chat_text_feedback'
        verbose_name = '文字反馈'
        verbose_name_plural = '文字反馈'
        ordering = ['-created_at']

    def __str__(self):
        user_info = f'{self.user.telephone}' if self.user else '游客'
        return f'{user_info} - {self.content[:30]} ({self.created_at})'