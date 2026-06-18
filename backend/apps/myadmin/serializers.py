from rest_framework import serializers
import os
from .models import KnowledgeDocument, DigitalHumanConfig, Notification
from apps.users.models import TUser


class KnowledgeDocumentSerializer(serializers.ModelSerializer):
    """
    知识库文档序列化器
    """
    # 创建者信息（只读）
    created_by_name = serializers.CharField(
        source='created_by.realname',
        read_only=True,
        label='创建者姓名'
    )

    # 分类显示名称
    category_display = serializers.CharField(
        source='get_category_display',
        read_only=True,
        label='分类'
    )

    # 状态显示名称
    status_display = serializers.CharField(
        source='get_status_display',
        read_only=True,
        label='状态'
    )

    # 文件大小（从磁盘读取）
    file_size = serializers.SerializerMethodField(label='文件大小')
    # 文件类型（从路径提取扩展名）
    file_type = serializers.SerializerMethodField(label='文件类型')
    # 文档内容（优先读磁盘，兜底 DB）
    content = serializers.SerializerMethodField(label='文档内容')

    def get_file_size(self, obj):
        try:
            if obj.file_path and os.path.exists(obj.file_path):
                return os.path.getsize(obj.file_path)
        except Exception:
            pass
        return None

    def get_file_type(self, obj):
        if obj.file_path:
            return obj.file_path.rsplit('.', 1)[-1].lower() if '.' in obj.file_path else None
        return None

    def _read_file_text(self, file_path, max_chars=2000):
        """从磁盘读取文本文件内容，上限 max_chars"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read(max_chars)
                if len(text) >= max_chars:
                    text += '\n\n...（内容过长，已截断）'
                return text
        except Exception:
            return None

    def get_content(self, obj):
        # 优先从磁盘读取（因为上传时未存入 DB），兜底用 DB 字段
        if obj.file_path and os.path.exists(obj.file_path):
            ext = os.path.splitext(obj.file_path)[1].lower()
            if ext in ('.txt',):
                text = self._read_file_text(obj.file_path)
                if text is not None:
                    return text
        return obj.content or ''

    class Meta:
        model = KnowledgeDocument
        fields = [
            'id', 'title', 'content', 'category', 'category_display',
            'tags', 'file_path', 'file_type', 'file_size',
            'status', 'status_display',
            'created_by', 'created_by_name', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'status', 'created_by', 'created_at', 'updated_at']

    def validate_tags(self, value):
        """验证标签格式"""
        if not isinstance(value, list):
            raise serializers.ValidationError('标签必须是一个列表')
        for tag in value:
            if not isinstance(tag, str):
                raise serializers.ValidationError('每个标签必须是字符串')
        return value

    def create(self, validated_data):
        """创建文档时自动设置创建者"""
        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            validated_data['created_by'] = request.user
        return super().create(validated_data)


class DigitalHumanConfigSerializer(serializers.ModelSerializer):
    """
    数字人配置序列化器
    """
    # 模型显示名称
    model_display = serializers.CharField(
        source='get_model_identifier_display',
        read_only=True,
        label='数字人模型'
    )

    class Meta:
        model = DigitalHumanConfig
        fields = ['id', 'model_identifier', 'model_display', 'tts_provider', 'voice_id', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class DocumentUploadSerializer(serializers.Serializer):
    """
    文档上传序列化器（用于文件上传）
    """
    title = serializers.CharField(
        max_length=255,
        required=True,
        label='文档标题'
    )

    category = serializers.ChoiceField(
        choices=KnowledgeDocument.CATEGORY_CHOICES,
        required=True,
        label='文档分类'
    )

    tags = serializers.ListField(
        child=serializers.CharField(max_length=50),
        required=False,
        default=list,
        label='标签列表'
    )

    file = serializers.FileField(
        required=True,
        label='文档文件',
        help_text='支持格式：txt, pdf, docx'
    )

    def validate_file(self, value):
        """验证文件格式"""
        allowed_extensions = ['.txt', '.pdf', '.docx', '.doc']
        import os
        ext = os.path.splitext(value.name)[1].lower()
        if ext not in allowed_extensions:
            raise serializers.ValidationError(
                f'不支持的文件格式。支持格式: {", ".join(allowed_extensions)}'
            )
        return value

    def validate_tags(self, value):
        """验证标签格式"""
        if not isinstance(value, list):
            raise serializers.ValidationError('标签必须是一个列表')
        return value


class NotificationSerializer(serializers.ModelSerializer):
    """
    消息通知序列化器
    """
    created_by_name = serializers.CharField(
        source='created_by.realname',
        read_only=True,
        label='创建者姓名'
    )

    class Meta:
        model = Notification
        fields = ['id', 'title', 'content', 'is_active',
                  'created_by', 'created_by_name', 'created_at']
        read_only_fields = ['id', 'created_by', 'created_at']

    def create(self, validated_data):
        """创建通知时自动设置创建者"""
        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            validated_data['created_by'] = request.user
        return super().create(validated_data)