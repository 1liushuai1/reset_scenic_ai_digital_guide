from rest_framework import serializers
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

    class Meta:
        model = KnowledgeDocument
        fields = [
            'id', 'title', 'content', 'category', 'category_display',
            'tags', 'file_path', 'status', 'status_display',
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