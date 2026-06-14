import shortuuid
from django.db import models
from django.conf import settings
from shortuuidfield import ShortUUIDField


class KnowledgeDocument(models.Model):
    """
    知识库文档模型
    """
    # 文档状态选项
    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('processing', '处理中'),
        ('completed', '已完成'),
        ('error', '处理失败'),
    ]

    # 文档分类选项
    CATEGORY_CHOICES = [
        ('scenic_intro', '景区介绍'),
        ('history_culture', '历史文化'),
        ('attraction', '景点详情'),
        ('service', '服务设施'),
        ('ticket', '票务信息'),
        ('transport', '交通指南'),
        ('other', '其他'),
    ]

    # 主键：使用短UUID，便于前端使用
    id = ShortUUIDField(
        primary_key=True,
        editable=False,
        verbose_name='文档ID'
    )

    # 文档标题
    title = models.CharField(
        max_length=255,
        verbose_name='文档标题'
    )

    # 文档内容（存储原始文本内容，用于后续处理）
    content = models.TextField(
        verbose_name='文档内容',
        blank=True,
        null=True
    )

    # 文档分类
    category = models.CharField(
        max_length=50,
        choices=CATEGORY_CHOICES,
        default='other',
        verbose_name='文档分类'
    )

    # 标签：使用JSON格式存储多个标签，便于灵活查询
    tags = models.JSONField(
        default=list,
        verbose_name='标签列表'
    )

    # 文件路径：存储上传文件的相对路径（相对于media目录）
    file_path = models.CharField(
        max_length=500,
        verbose_name='文件路径',
        blank=True,
        null=True
    )

    # 处理状态
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='处理状态'
    )

    # 创建者：外键关联用户模型，记录上传者
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='uploaded_documents',
        verbose_name='创建者'
    )

    # 时间戳
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='更新时间'
    )

    class Meta:
        db_table = 'knowledge_document'
        verbose_name = '知识库文档'
        verbose_name_plural = '知识库文档'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status'], name='idx_doc_status'),
            models.Index(fields=['category'], name='idx_doc_category'),
            models.Index(fields=['created_by'], name='idx_doc_created_by'),
        ]

    def __str__(self):
        return f'{self.title} ({self.get_category_display()})'


class DigitalHumanConfig(models.Model):
    """
    数字人配置模型（单例）
    """
    # 模型标识符选项
    MODEL_CHOICES = [
        ('March7th', 'March7th'),
        ('haru_greeter_pro_jp', 'Haru Greeter Pro JP'),
        ('natori_pro_zh', 'Natori Pro ZH'),
    ]

    # 主键：固定为1，确保单例
    id = models.IntegerField(
        primary_key=True,
        default=1,
        editable=False,
        verbose_name='配置ID'
    )

    # 数字人模型标识符
    model_identifier = models.CharField(
        max_length=50,
        choices=MODEL_CHOICES,
        default='March7th',
        verbose_name='数字人模型'
    )

    # TTS 提供者
    TTS_PROVIDER_CHOICES = [
        ('edge_tts', 'Edge-TTS（免费）'),
        ('qwen_tts', 'Qwen3-TTS（阿里云百炼）'),
    ]
    tts_provider = models.CharField(
        max_length=20,
        choices=TTS_PROVIDER_CHOICES,
        default='edge_tts',
        verbose_name='TTS 提供者'
    )

    # 语音合成音色ID
    voice_id = models.CharField(
        max_length=100,
        default='zh-CN-XiaoxiaoNeural',
        verbose_name='语音音色ID'
    )

    # 时间戳
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='更新时间'
    )

    class Meta:
        db_table = 'digital_human_config'
        verbose_name = '数字人配置'
        verbose_name_plural = '数字人配置'

    def __str__(self):
        return f'数字人配置 (模型: {self.model_identifier}, 音色: {self.voice_id})'

    def save(self, *args, **kwargs):
        """确保只有一条记录（单例模式）"""
        self.id = 1
        super().save(*args, **kwargs)

    @classmethod
    def get_singleton(cls):
        """获取单例配置，如果不存在则创建默认配置"""
        obj, created = cls.objects.get_or_create(id=1)
        return obj


class Notification(models.Model):
    """
    消息通知模型
    管理员撰写通知 → 游客端数字人自动接收并播报
    """
    id = ShortUUIDField(
        primary_key=True,
        editable=False,
        verbose_name='通知ID'
    )

    title = models.CharField(
        max_length=200,
        verbose_name='通知标题'
    )

    content = models.TextField(
        verbose_name='通知内容'
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name='是否启用'
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_notifications',
        verbose_name='创建者'
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )

    class Meta:
        db_table = 'notification'
        verbose_name = '消息通知'
        verbose_name_plural = '消息通知'
        ordering = ['-created_at']

    def __str__(self):
        return f'通知: {self.title}'