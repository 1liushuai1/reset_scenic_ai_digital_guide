import json
import os
import jieba
from datetime import datetime, timedelta
from django.conf import settings
from django.db.models import Count, Avg, Q
from django.utils import timezone
from rest_framework import viewsets, status, views
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.renderers import JSONRenderer
from .models import KnowledgeDocument, DigitalHumanConfig, Notification
from .serializers import (
    KnowledgeDocumentSerializer,
    DigitalHumanConfigSerializer,
    DocumentUploadSerializer,
    NotificationSerializer,
)
from .permissions import IsSuperUser
from apps.chat.models import Session, Interaction, TextFeedback
import   logging

logger = logging.getLogger(__name__)


class KnowledgeDocumentViewSet(viewsets.ModelViewSet):
    """
    知识库文档管理视图集
    仅允许超级用户访问
    支持列表、创建、删除操作
    """
    queryset = KnowledgeDocument.objects.all()
    permission_classes = [IsAuthenticated, IsSuperUser]

    def get_serializer_class(self):
        """根据请求方法选择序列化器"""
        if self.action == 'create':
            return DocumentUploadSerializer
        return KnowledgeDocumentSerializer

    def list(self, request, *args, **kwargs):
        """获取文档列表"""
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    def create(self, request, *args, **kwargs):
        """上传文档并添加到知识库"""
        serializer = DocumentUploadSerializer(data=request.data)
        if serializer.is_valid():
            try:
                # 获取上传的文件
                uploaded_file = serializer.validated_data['file']
                title = serializer.validated_data['title']
                category = serializer.validated_data['category']
                tags = serializer.validated_data.get('tags', [])

                # 创建 media/knowledge 目录（如果不存在）
                knowledge_dir = os.path.join(settings.MEDIA_ROOT, 'knowledge')
                os.makedirs(knowledge_dir, exist_ok=True)

                # 生成唯一文件名
                import uuid
                file_ext = os.path.splitext(uploaded_file.name)[1]
                filename = f"{uuid.uuid4().hex}{file_ext}"
                file_path = os.path.join(knowledge_dir, filename)

                # 保存文件
                with open(file_path, 'wb+') as destination:
                    for chunk in uploaded_file.chunks():
                        destination.write(chunk)

                # 创建文档记录（状态为pending）
                document = KnowledgeDocument.objects.create(
                    title=title,
                    category=category,
                    tags=tags,
                    file_path=file_path,
                    status='pending',
                    created_by=request.user
                )

                try:
                    # 调用 RAG 服务添加文档
                    from rag_service import get_rag_service
                    rag_service = get_rag_service()
                    rag_service.add_document(file_path, doc_id=str(document.id), category=document.category)

                    # 更新文档状态为已完成
                    document.status = 'completed'
                    document.save()

                    # 序列化返回结果
                    result_serializer = KnowledgeDocumentSerializer(document)
                    return Response(result_serializer.data, status=status.HTTP_201_CREATED)

                except Exception as e:
                    # 处理失败，更新状态为错误
                    document.status = 'error'
                    document.save()
                    logger.error(f'RAG服务添加文档失败: {str(e)}')
                    return Response(
                        {'error': f'文档添加失败: {str(e)}'},
                        status=status.HTTP_500_INTERNAL_SERVER_ERROR
                    )

            except Exception as e:
                logger.error(f'文档上传失败: {str(e)}')
                return Response(
                    {'error': f'文档上传失败: {str(e)}'},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def destroy(self, request, *args, **kwargs):
        """删除文档（同步清理向量库和物理文件）"""
        instance = self.get_object()
        doc_id = str(instance.id)
        file_path = instance.file_path

        # 步骤1：先清理向量库（优先按 doc_id 删除）
        try:
            from rag_service import get_rag_service
            rag_service = get_rag_service()
            rag_service.delete_document(doc_id=doc_id)
            logger.info(f"向量库清理完成: doc_id={doc_id}")
        except Exception as e:
            logger.warning(f"向量库清理失败（不影响后续操作）: {e}")

        # 步骤2：删除物理文件
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
                logger.info(f"已删除物理文件: {file_path}")
            except Exception as e:
                logger.error(f"物理文件删除失败（继续删除数据库记录）: {e}")

        # 步骤3：删除数据库记录
        try:
            instance.delete()
            logger.info(f"已删除数据库记录: id={doc_id}")
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            logger.error(f"数据库记录删除失败: {str(e)}")
            return Response(
                {'error': f'文档删除失败: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class DigitalHumanConfigViewSet(viewsets.ModelViewSet):
    """
    数字人配置管理视图集（单例）
    明确只返回 JSON，避免 BrowsableAPIRenderer 的任何干扰
    """
    serializer_class = DigitalHumanConfigSerializer
    renderer_classes = [JSONRenderer]
    http_method_names = ['get', 'put', 'patch']

    def get_permissions(self):
        from rest_framework.permissions import AllowAny
        if self.action in ['list', 'retrieve']:
            return [AllowAny()]
        return [IsAuthenticated(), IsSuperUser()]

    def get_object(self):
        return DigitalHumanConfig.get_singleton()

    def list(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        logger.info(f"[DigitalHumanConfig] GET list 返回配置: model={serializer.data.get('model_identifier')}, voice={serializer.data.get('voice_id')}")
        return Response(serializer.data)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        logger.info(f"[DigitalHumanConfig] GET retrieve 返回配置: model={serializer.data.get('model_identifier')}, voice={serializer.data.get('voice_id')}")
        return Response(serializer.data)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=False)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class NotificationViewSet(viewsets.ModelViewSet):
    """
    消息通知管理视图集
    管理员 CRUD，游客通过 latest 端点获取最新通知
    """
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated, IsSuperUser]
    http_method_names = ['get', 'post', 'delete', 'head', 'options']

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        is_active = request.query_params.get('active')
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() == 'true')
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def destroy(self, request, *args, **kwargs):
        """软删除：设置 is_active=False"""
        instance = self.get_object()
        instance.is_active = False
        instance.save(update_fields=['is_active'])
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @action(detail=False, methods=['get'], permission_classes=[AllowAny])
    def latest(self, request):
        """公开端点：获取最新活跃通知（游客可访问，支持 ?limit=N 获取多条）"""
        limit = int(request.query_params.get('limit', 1))
        notifications = Notification.objects.filter(
            is_active=True
        ).order_by('-created_at')[:max(limit, 1)]
        if limit == 1:
            noti = notifications.first()
            if noti:
                serializer = self.get_serializer(noti)
                return Response(serializer.data)
            return Response({'active': False})
        serializer = self.get_serializer(notifications, many=True)
        return Response(serializer.data)


class ReportView(views.APIView):
    """
    数据分析报告视图
    统计高频问题、情感趋势等
    """
    permission_classes = [IsAuthenticated, IsSuperUser]

    def get(self, request):
        """生成分析报告"""
        # 获取查询参数
        start_date = request.query_params.get('start')
        end_date = request.query_params.get('end')

        # 设置日期范围（默认最近7天）
        if not start_date or not end_date:
            end_date = timezone.now().date()
            start_date = end_date - timedelta(days=7)
        else:
            try:
                start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
                end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
            except ValueError:
                return Response(
                    {'error': '日期格式错误，请使用YYYY-MM-DD格式'},
                    status=status.HTTP_400_BAD_REQUEST
                )

        # 确保结束日期不小于开始日期
        if end_date < start_date:
            return Response(
                {'error': '结束日期不能早于开始日期'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # 1. 高频问题统计（使用jieba分词）
            interactions = Interaction.objects.filter(
                created_at__date__range=[start_date, end_date]
            ).exclude(input_content__isnull=True).exclude(input_content='')

            # 收集所有输入内容
            all_text = ' '.join([interaction.input_content for interaction in interactions])

            # 使用jieba分词并统计词频
            words = jieba.cut(all_text)
            from collections import Counter
            word_freq = Counter(words)

            # 过滤停用词和短词
            stop_words = {'的', '了', '在', '是', '我', '有', '和', '就', '不', '人', '都', '一', '一个', '上', '也', '很', '到', '说', '要', '去', '你', '会', '着', '没有', '看', '好', '问', '吗', '呢', '啊', '呀'}
            filtered_words = {word: count for word, count in word_freq.items()
                             if word not in stop_words and len(word) > 1 and count > 1}

            # 取前20个高频词
            hot_topics = [{'word': word, 'count': count}
                         for word, count in sorted(filtered_words.items(),
                                                  key=lambda x: x[1], reverse=True)[:20]]

            # 为每个热门话题计算情感分数（基于包含该词的交互记录）
            for topic in hot_topics:
                word = topic['word']
                matching = [i for i in interactions if word in (i.input_content or '')]
                if matching:
                    scores = []
                    for m in matching:
                        label = m.emotion_label or 'neutral'
                        if label == 'positive':
                            scores.append(1)
                        elif label == 'negative':
                            scores.append(-1)
                        else:
                            scores.append(0)
                    topic['sentiment_score'] = round(sum(scores) / len(scores), 2)
                else:
                    topic['sentiment_score'] = 0

            # 2. 情感趋势分析（按日期和情感标签分组）
            emotion_trend_data = Interaction.objects.filter(
                created_at__date__range=[start_date, end_date],
                emotion_label__isnull=False
            ).exclude(emotion_label='').values('created_at__date', 'emotion_label').annotate(
                count=Count('id')
            ).order_by('created_at__date')

            # 格式化为前端需要的格式
            emotion_trend = {}
            for item in emotion_trend_data:
                date_str = item['created_at__date'].strftime('%Y-%m-%d')
                emotion = item['emotion_label']
                count = item['count']

                if date_str not in emotion_trend:
                    emotion_trend[date_str] = {}
                emotion_trend[date_str][emotion] = count

            # 3. 生成建议
            suggestions = self._generate_suggestions(interactions, hot_topics, emotion_trend)

            # 返回结果
            return Response({
                'date_range': {
                    'start': start_date.strftime('%Y-%m-%d'),
                    'end': end_date.strftime('%Y-%m-%d')
                },
                'hot_topics': hot_topics,
                'emotion_trend': emotion_trend,
                'suggestions': suggestions
            })

        except Exception as e:
            logger.error(f'生成报告失败: {str(e)}')
            return Response(
                {'error': f'生成报告失败: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def _generate_suggestions(self, interactions, hot_topics, emotion_trend):
        """生成分析建议"""
        suggestions = []

        # 基于高频话题的建议
        if hot_topics:
            top_topic = hot_topics[0]['word']
            suggestions.append(f"用户最关注的话题是「{top_topic}」，建议在知识库中增加相关内容。")

        # 基于情感分布的建议
        emotion_counts = {}
        for date_data in emotion_trend.values():
            for emotion, count in date_data.items():
                emotion_counts[emotion] = emotion_counts.get(emotion, 0) + count

        if emotion_counts:
            dominant_emotion = max(emotion_counts.items(), key=lambda x: x[1])[0]
            suggestions.append(f"用户情感以「{dominant_emotion}」为主，可优化回答策略以提升用户体验。")

        # 基于交互数量的建议
        total_interactions = interactions.count()
        if total_interactions > 100:
            suggestions.append(f"近期用户交互活跃（共{total_interactions}次），系统运行良好。")
        elif total_interactions < 10:
            suggestions.append("近期用户交互较少，建议推广系统使用。")

        # 默认建议
        if not suggestions:
            suggestions.append("数据量较少，建议收集更多用户反馈进行分析。")

        return suggestions


class AdminAssistantView(views.APIView):
    """
    管理后台自然语言助手（LLM Function Calling 版）
    接受 POST { text: "用户输入" }，由 LLM 自主决策调用哪个工具
    """
    permission_classes = [IsAuthenticated, IsSuperUser]

    # ── Tool 定义（OpenAI / DeepSeek 兼容格式）──
    TOOLS = [
        {
            "type": "function",
            "function": {
                "name": "get_today_visitors",
                "description": "查询今日景区访问人次",
                "parameters": {"type": "object", "properties": {}},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_hot_topics",
                "description": "查询今日游客热门问题Top3",
                "parameters": {"type": "object", "properties": {}},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "analyze_heatmap",
                "description": "分析今日景区热力图签到数据，查看各景点人流分布、哪些区域拥挤需要关注",
                "parameters": {"type": "object", "properties": {}},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "draft_notification",
                "description": "【仅起草】AI生成一条通知草稿（标题+内容），有热力图数据时参考数据，无数据时根据用户意图起草。返回后由管理员审核确认再发送。用户说'帮我写/起草/生成一条通知'时使用此工具，不要用 create_notification",
                "parameters": {"type": "object", "properties": {}},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "create_notification",
                "description": "【直接发送】立即创建并推送一条通知给所有游客，无需管理员审核。仅当用户明确说'发/发送/推送一条通知'时使用。用户说'写/起草'时绝对不要调用此工具",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "title": {
                            "type": "string",
                            "description": "通知标题，10字以内",
                        },
                        "content": {
                            "type": "string",
                            "description": "通知正文，50-200字",
                        },
                    },
                    "required": ["title", "content"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_dashboard_overview",
                "description": "获取管理后台完整仪表盘数据概览，包括今日/本周访问人次、互动次数、平均响应延迟、满意度趋势、系统可用率等核心运营指标",
                "parameters": {"type": "object", "properties": {}},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "navigate_to_report",
                "description": "跳转到数据分析报告页面",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "period": {
                            "type": "string",
                            "description": "时间范围",
                            "enum": ["上周", "最近7天", "本月"],
                        },
                    },
                    "required": ["period"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "export_report",
                "description": "导出情感分析报告为Excel文件",
                "parameters": {"type": "object", "properties": {}},
            },
        },
    ]

    # ── 工具执行 ──
    def _execute_tool(self, tool_name: str, tool_args: dict, request) -> dict:
        """执行工具并返回 {action, message, ...} 结构化结果"""
        today = timezone.now().date()

        if tool_name == 'get_today_visitors':
            count = Session.objects.filter(start_time__date=today).count()
            return {
                'action': 'show_message',
                'message': f'今日访问人次为 {count} 人',
            }

        elif tool_name == 'get_hot_topics':
            hot = (
                Interaction.objects
                .filter(created_at__date=today)
                .exclude(input_content__isnull=True)
                .exclude(input_content='')
                .values('input_content')
                .annotate(count=Count('id'))
                .order_by('-count')[:3]
            )
            if hot:
                lines = ['今日热门问题 Top3：']
                for idx, item in enumerate(hot, 1):
                    q = item['input_content'][:40] + ('...' if len(item['input_content']) > 40 else '')
                    lines.append(f"{idx}. {q}（{item['count']}次）")
                return {'action': 'show_message', 'message': '\n'.join(lines)}
            return {'action': 'show_message', 'message': '今日暂无交互数据'}

        elif tool_name == 'analyze_heatmap':
            from apps.heatmap.models import HeatmapCheckin
            from apps.heatmap.views import cluster_checkins_to_spots
            today_checkins = HeatmapCheckin.objects.filter(created_at__date=today)
            total = today_checkins.count()
            if total > 0:
                spots = cluster_checkins_to_spots(today_checkins)
                spot_lines = '、'.join([f"{s['name']}{s['count']}人" for s in spots[:3]])
                msg = f"今日共 {total} 次签到。热门区域：{spot_lines}。建议前往「景区热力图」页面查看实时热力分布。"
            else:
                msg = "今日暂无签到数据。可前往「景区热力图」页面查看模拟热力分布。"
            return {
                'action': 'redirect',
                'message': msg,
                'redirect_url': '/myadmin/heatmap',
            }

        elif tool_name == 'draft_notification':
            from apps.heatmap.models import HeatmapCheckin
            from apps.heatmap.views import cluster_checkins_to_spots, _call_llm
            now = timezone.now()
            two_hours_ago = now - timedelta(hours=2)
            recent = HeatmapCheckin.objects.filter(created_at__gte=two_hours_ago)
            total = recent.count()
            user_request = getattr(self, '_last_user_text', '')

            if total > 0:
                spots = cluster_checkins_to_spots(recent)
                top3 = spots[:3]
                spot_lines = '\n'.join([
                    f"- {s['name']}：{s['count']}人"
                    for s in spots if s['count'] > 0
                ])
                prompt = (
                    f"你是灵山胜境景区的运营助手。请基于以下签到数据和用户意图，为管理员撰写一条推送给游客的通知。\n\n"
                    f"近2小时景区签到分布（仅供你分析，不可在通知中暴露具体人数）：\n{spot_lines}\n"
                    f"总签到 {total} 人次。\n"
                    f"管理员意图：{user_request}\n\n"
                    f"要求：\n"
                    f"1. 标题：10字以内，醒目简洁\n"
                    f"2. 内容：50-120字，用「人流较多」「相对拥挤」「推荐前往」等定性描述，严禁出现任何数字\n"
                    f"3. 语气亲切，像景区温馨提示\n"
                    f"4. 输出格式严格为两行，第一行「标题：xxx」，第二行「内容：xxx」"
                )
                llm_result = _call_llm(prompt)
                lines = llm_result.strip().split('\n')
                draft_title = ''
                draft_content = ''
                for line in lines:
                    if line.startswith('标题：') or line.startswith('标题:'):
                        draft_title = line.split('：', 1)[-1].split(':', 1)[-1].strip()
                    elif line.startswith('内容：') or line.startswith('内容:'):
                        draft_content = line.split('：', 1)[-1].split(':', 1)[-1].strip()

                if not draft_title and not draft_content:
                    draft_title = f"{top3[0]['name']}人流较多" if top3 else "景区温馨提示"
                    draft_content = f"当前{top3[0]['name']}区域人流较为密集，建议游客优先前往" + \
                        f"{'、'.join([s['name'] for s in top3[1:3]]) if len(top3) > 1 else '其他区域'}游览。感谢您的配合！"

                Notification.objects.create(
                    title=draft_title[:200],
                    content=draft_content[:500],
                    is_active=True,
                    created_by=request.user if request.user.is_authenticated else None,
                )
                return {
                    'action': 'draft_notification',
                    'message': f"已根据热力图数据为您生成通知并发布：\n\n📌 标题：{draft_title}\n📝 内容：{draft_content}\n\n游客端首页已可见，点击下方按钮跳转到消息通知页面管理。",
                    'draft_title': draft_title,
                    'draft_content': draft_content,
                }

            # 无热力图数据时，根据用户意图起草
            prompt = (
                f"你是灵山胜境景区的运营助手。请根据管理员的要求，为游客起草一条通知。\n\n"
                f"管理员要求：{user_request}\n\n"
                f"要求：\n"
                f"1. 标题：10字以内，醒目简洁\n"
                f"2. 内容：50-120字，语气亲切，像景区温馨提示\n"
                f"3. 输出格式严格为两行，第一行「标题：xxx」，第二行「内容：xxx」"
            )
            llm_result = _call_llm(prompt)
            lines = llm_result.strip().split('\n')
            draft_title = ''
            draft_content = ''
            for line in lines:
                if line.startswith('标题：') or line.startswith('标题:'):
                    draft_title = line.split('：', 1)[-1].split(':', 1)[-1].strip()
                elif line.startswith('内容：') or line.startswith('内容:'):
                    draft_content = line.split('：', 1)[-1].split(':', 1)[-1].strip()

            Notification.objects.create(
                title=draft_title[:200],
                content=draft_content[:500],
                is_active=True,
                created_by=request.user if request.user.is_authenticated else None,
            )
            return {
                'action': 'draft_notification',
                'message': f"已为您生成通知并发布：\n\n📌 标题：{draft_title}\n📝 内容：{draft_content}\n\n游客端首页已可见，点击下方按钮跳转到消息通知页面管理。",
                'draft_title': draft_title,
                'draft_content': draft_content,
            }

        elif tool_name == 'create_notification':
            title = (tool_args.get('title') or '').strip()
            content = (tool_args.get('content') or '').strip()
            if not title or not content:
                return {
                    'action': 'show_message',
                    'message': '创建通知失败：标题和内容不能为空。请提供完整的标题和内容后重试。',
                }
            noti = Notification.objects.create(
                title=title[:200],
                content=content[:500],
                created_by=request.user if request.user.is_authenticated else None,
            )
            return {
                'action': 'show_message',
                'message': f'通知「{noti.title}」已成功创建并推送给游客。游客端将在30秒内收到该通知。',
            }

        elif tool_name == 'get_dashboard_overview':
            week_ago = today - timedelta(days=7)
            two_weeks_ago = today - timedelta(days=14)

            session_stats = Session.objects.filter(
                start_time__date__gte=two_weeks_ago
            ).aggregate(
                today_visitors=Count('pk', filter=Q(start_time__date=today)),
                week_visitors=Count('pk', filter=Q(start_time__date__gte=week_ago)),
                last_week_visitors=Count('pk', filter=Q(
                    start_time__date__gte=two_weeks_ago,
                    start_time__date__lt=week_ago,
                )),
            )

            interaction_stats = Interaction.objects.filter(
                created_at__date__gte=today
            ).aggregate(
                today_count=Count('pk'),
                today_avg_latency=Avg('latency_ms', filter=Q(latency_ms__isnull=False)),
            )

            # 满意度：今日 like / (like + dislike)
            like_count = Interaction.objects.filter(
                created_at__date=today, feedback='like'
            ).count()
            dislike_count = Interaction.objects.filter(
                created_at__date=today, feedback='dislike'
            ).count()
            total_feedback = like_count + dislike_count
            satisfaction = f"{round(like_count / total_feedback * 100, 1)}%" if total_feedback > 0 else "暂无数据"

            # 系统可用率（简化：24h内无异常会话就算100%）
            ended_today = Session.objects.filter(
                end_time__date=today, status='ended'
            ).count()
            active_today = Session.objects.filter(status='active').count()
            availability = f"{round(active_today / max(active_today + ended_today, 1) * 100, 1)}%"

            msg_lines = [
                "📊 今日运营概览：",
                f"今日访问：{session_stats['today_visitors']} 人次",
                f"本周累计：{session_stats['week_visitors']} 人次（上周同期 {session_stats['last_week_visitors']} 人次）",
                f"今日互动：{interaction_stats['today_count']} 次",
                f"平均响应：{interaction_stats['today_avg_latency'] or 0:.0f}ms",
                f"满意度：{satisfaction}",
                f"系统可用率：{availability}",
            ]
            return {
                'action': 'show_message',
                'message': '\n'.join(msg_lines),
            }

        elif tool_name == 'navigate_to_report':
            period = (tool_args.get('period') or '').strip()
            today_weekday = today.weekday()
            if '上周' in period:
                last_monday = today - timedelta(days=today_weekday + 7)
                last_sunday = last_monday + timedelta(days=6)
            elif '本月' in period:
                last_monday = today.replace(day=1)
                last_sunday = today
            else:  # 默认最近7天
                last_monday = today - timedelta(days=7)
                last_sunday = today
            start_str = last_monday.strftime('%Y-%m-%d')
            end_str = last_sunday.strftime('%Y-%m-%d')
            return {
                'action': 'redirect',
                'redirect_url': f'/myadmin/report?start={start_str}&end={end_str}',
                'message': f'已为您跳转到数据分析报告（{start_str} ~ {end_str}）',
            }

        elif tool_name == 'export_report':
            return {
                'action': 'trigger_export',
                'message': '正在为您导出情感报告，请查看下载文件',
            }

        return {'action': 'show_message', 'message': '抱歉，该功能暂不可用。'}

    # ── LLM 调用 ──
    def _call_deepseek(self, messages: list) -> dict:
        """调用 DeepSeek API（支持 function calling），返回完整响应 JSON"""
        api_key = getattr(settings, 'DEEPSEEK_API_KEY', '')
        if not api_key:
            raise RuntimeError('DEEPSEEK_API_KEY 未配置')

        import requests as _requests
        url = 'https://api.deepseek.com/v1/chat/completions'
        headers = {
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
        }
        payload = {
            'model': 'deepseek-v4-flash',
            'messages': messages,
            'temperature': 0.4,
            'max_tokens': 500,
        }
        # 首轮带 tools，后续不带
        if not any(m.get('role') == 'tool' for m in messages):
            payload['tools'] = self.TOOLS

        resp = _requests.post(url, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
        return resp.json()

    # ── 主入口 ──
    def post(self, request):
        text = (request.data.get('text', '') or '').strip()
        if not text:
            return Response(
                {'error': '请输入指令内容'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        self._last_user_text = text  # 供 _execute_tool 在无数据时起草通知使用

        # ── 第一层：高频指令直接命中，零延迟 ──
        fast = self._fast_path(text)
        if fast is not None:
            return Response(fast)

        # ── 第二层：自然语言走 LLM Function Calling ──
        try:
            messages = [
                {
                    'role': 'system',
                    'content': (
                        '你是灵山胜境景区管理后台的智能助手。'
                        '根据用户意图调用合适的工具，然后用自然语言告知结果。'
                        '不要编造数据，工具返回什么就说什么。'
                        '\n\n重要规则：'
                        '\n- 用户说"写/起草/生成通知"→ 调用 draft_notification（只起草草稿，需审核）'
                        '\n- 用户说"发/发送/推送通知"→ 调用 create_notification（直接发送，不审核）'
                        '\n- 用户说"导出/下载/报表/Excel"→ 调用 export_report（真正导出文件，不要只展示数据）'
                        '\n- 用户问运营数据/仪表盘/概览 → 调用 get_dashboard_overview'
                        '\n- 禁止把"导出"当作"查看数据"，导出必须调用 export_report'
                    ),
                },
                {'role': 'user', 'content': text},
            ]

            resp = self._call_deepseek(messages)
            choice = resp['choices'][0]
            msg = choice['message']

            if not msg.get('tool_calls'):
                return Response({
                    'action': 'show_message',
                    'message': msg.get('content', '抱歉，我无法理解您的请求。'),
                })

            # 清掉 assistant 的闲聊内容，避免二轮对话时模型"学"到 tool_call 文本
            msg['content'] = None
            messages.append(msg)
            tool_result = None
            for tc in msg['tool_calls']:
                func = tc['function']
                tool_name = func['name']
                tool_args = json.loads(func.get('arguments', '{}'))
                result = self._execute_tool(tool_name, tool_args, request)
                tool_result = result
                messages.append({
                    'role': 'tool',
                    'tool_call_id': tc['id'],
                    'content': json.dumps(result, ensure_ascii=False),
                })

            resp2 = self._call_deepseek(messages)
            llm_message = resp2['choices'][0]['message'].get('content', '')

            # 防止模型在二轮仍返回 tool_calls 造成循环
            if resp2['choices'][0]['message'].get('tool_calls'):
                llm_message = llm_message or '操作已完成，请在通知管理中查看。'

            if tool_result and llm_message:
                tool_result['message'] = llm_message

            return Response(tool_result or {
                'action': 'show_message',
                'message': llm_message or '操作完成',
            })

        except Exception as e:
            logger.error(f'AdminAssistant LLM 调用失败: {e}')
            import traceback
            traceback.print_exc()
            return Response(self._fallback_rule(text))

    # ── 高频指令快速通道 ──
    def _fast_path(self, text: str):
        """命中即返回 dict，未命中返回 None"""
        today = timezone.now().date()

        # 仪表盘概览 / 运营数据
        if any(kw in text for kw in ('仪表盘概览', '运营概览', '运营数据', '今日数据概览', '整体数据', '跑一遍数据')):
            week_ago = today - timedelta(days=7)
            two_weeks_ago = today - timedelta(days=14)
            session_stats = Session.objects.filter(start_time__date__gte=two_weeks_ago).aggregate(
                today_visitors=Count('pk', filter=Q(start_time__date=today)),
                week_visitors=Count('pk', filter=Q(start_time__date__gte=week_ago)),
                last_week_visitors=Count('pk', filter=Q(
                    start_time__date__gte=two_weeks_ago, start_time__date__lt=week_ago,
                )),
            )
            interaction_stats = Interaction.objects.filter(created_at__date__gte=today).aggregate(
                today_count=Count('pk'),
                today_avg_latency=Avg('latency_ms', filter=Q(latency_ms__isnull=False)),
            )
            like_count = Interaction.objects.filter(created_at__date=today, feedback='like').count()
            dislike_count = Interaction.objects.filter(created_at__date=today, feedback='dislike').count()
            total_fb = like_count + dislike_count
            satisfaction = f"{round(like_count / total_fb * 100, 1)}%" if total_fb > 0 else "暂无"
            msg_lines = [
                "📊 今日运营概览：",
                f"今日访问：{session_stats['today_visitors']} 人次",
                f"本周累计：{session_stats['week_visitors']} 人次（上周同期 {session_stats['last_week_visitors']} 人次）",
                f"今日互动：{interaction_stats['today_count']} 次",
                f"平均响应：{interaction_stats['today_avg_latency'] or 0:.0f}ms",
                f"满意度：{satisfaction}",
            ]
            return {'action': 'show_message', 'message': '\n'.join(msg_lines)}

        # 今日访问量
        if any(kw in text for kw in ('今日访问量', '今天多少人', '今日访问', '今天访问')):
            count = Session.objects.filter(start_time__date=today).count()
            return {'action': 'show_message', 'message': f'今日访问人次为 {count} 人'}

        # 热门问题
        if any(kw in text for kw in ('热门问题', '高频问题')):
            hot = (
                Interaction.objects.filter(created_at__date=today)
                .exclude(input_content__isnull=True).exclude(input_content='')
                .values('input_content').annotate(count=Count('id'))
                .order_by('-count')[:3]
            )
            if hot:
                lines = ['今日热门问题 Top3：']
                for idx, item in enumerate(hot, 1):
                    q = item['input_content'][:40] + ('...' if len(item['input_content']) > 40 else '')
                    lines.append(f"{idx}. {q}（{item['count']}次）")
                return {'action': 'show_message', 'message': '\n'.join(lines)}
            return {'action': 'show_message', 'message': '今日暂无交互数据'}

        # 导出情感报告
        if any(kw in text for kw in ('导出情感报告', '导出 excel', '导出数据', '导出报告')):
            return {'action': 'trigger_export', 'message': '正在为您导出情感报告，请查看下载文件'}

        # 上周报告
        if any(kw in text for kw in ('上周报告', '上周数据')):
            today_weekday = today.weekday()
            last_monday = today - timedelta(days=today_weekday + 7)
            last_sunday = last_monday + timedelta(days=6)
            start_str = last_monday.strftime('%Y-%m-%d')
            end_str = last_sunday.strftime('%Y-%m-%d')
            return {
                'action': 'redirect',
                'redirect_url': f'/myadmin/report?start={start_str}&end={end_str}',
                'message': f'已为您跳转到上周数据分析报告（{start_str} ~ {end_str}）',
            }

        # 帮我发通知（直接发送，不走草稿）— 必须在热力图检查之前，否则"拥挤"等词会先命中
        if any(kw in text for kw in ('帮我发通知', '发送通知', '发一条通知', '推送通知', '帮我发一条', '发送一条通知')):
            # 用 LLM 提取标题和内容 → 直接创建
            try:
                from apps.heatmap.views import _call_llm
                prompt = (
                    "你是景区运营助手。用户想直接发送一条通知给游客。请根据用户意图生成通知内容。\n"
                    f"用户指令：{text}\n\n"
                    "要求：\n"
                    "1. 标题：10字以内\n"
                    "2. 内容：50-200字，语气亲切\n"
                    "3. 输出格式严格为两行，第一行「标题：xxx」，第二行「内容：xxx」"
                )
                llm_result = _call_llm(prompt)
                lines = llm_result.strip().split('\n')
                draft_title, draft_content = '', ''
                for line in lines:
                    if '标题：' in line or '标题:' in line:
                        draft_title = line.split('：', 1)[-1].split(':', 1)[-1].strip()
                    elif '内容：' in line or '内容:' in line:
                        draft_content = line.split('：', 1)[-1].split(':', 1)[-1].strip()
                if draft_title and draft_content:
                    noti = Notification.objects.create(
                        title=draft_title[:200],
                        content=draft_content[:500],
                        created_by=self.request.user if self.request.user.is_authenticated else None,
                    )
                    return {
                        'action': 'show_message',
                        'message': f'通知「{noti.title}」已成功创建并推送给游客。',
                    }
                return {'action': 'show_message', 'message': '未能解析通知内容，请提供明确的标题和正文。'}
            except Exception as e:
                logger.error(f'快速通道-发送通知失败: {e}')
                return {'action': 'show_message', 'message': f'发送通知时出错：{e}'}

        # 帮我写通知（匹配"帮我写/生成/起草...通知"等变体）
        if any(kw in text for kw in ('帮我写通知', '撰写通知', '生成通知', '帮我写一条通知', '写一条通知', '草拟通知')) \
           or ('通知' in text and any(kw in text for kw in ('写一份', '写个', '生成一份', '生成个', '起草一份', '起草个', '草拟一份', '草拟个', '帮我写', '帮我生成', '帮我起草', '帮我草拟'))):
            try:
                from apps.heatmap.views import cluster_checkins_to_spots, _call_llm
                from apps.heatmap.models import HeatmapCheckin
                now = timezone.now()
                two_hours_ago = now - timedelta(hours=2)
                recent = HeatmapCheckin.objects.filter(created_at__gte=two_hours_ago)
                total = recent.count()

                if total > 0:
                    spots = cluster_checkins_to_spots(recent)
                    top3 = spots[:3]
                    spot_lines = '\n'.join([f"- {s['name']}：{s['count']}人" for s in spots if s['count'] > 0])
                    prompt = (
                        f"你是灵山胜境景区的运营助手。请基于以下签到数据和用户意图，为管理员撰写一条推送给游客的通知。\n\n"
                        f"近2小时景区签到分布（仅供你分析，不可在通知中暴露具体人数）：\n{spot_lines}\n"
                        f"总签到 {total} 人次。\n"
                        f"管理员意图：{text}\n\n"
                        f"要求：\n"
                        f"1. 标题：10字以内，醒目简洁\n"
                        f"2. 内容：50-120字，用「人流较多」「相对拥挤」「推荐前往」等定性描述，严禁出现任何数字\n"
                        f"3. 语气亲切，像景区温馨提示\n"
                        f"4. 输出格式严格为两行，第一行「标题：xxx」，第二行「内容：xxx」"
                    )
                    llm_result = _call_llm(prompt)
                    lines = llm_result.strip().split('\n')
                    draft_title, draft_content = '', ''
                    for line in lines:
                        if '标题：' in line or '标题:' in line:
                            draft_title = line.split('：', 1)[-1].split(':', 1)[-1].strip()
                        elif '内容：' in line or '内容:' in line:
                            draft_content = line.split('：', 1)[-1].split(':', 1)[-1].strip()
                    if not draft_title:
                        draft_title = f"{top3[0]['name']}人流较多" if top3 else "景区温馨提示"
                        draft_content = f"当前{top3[0]['name']}区域人流较为密集，建议游客优先前往" + \
                            f"{'、'.join([s['name'] for s in top3[1:3]]) if len(top3) > 1 else '其他区域'}游览。"
                    Notification.objects.create(
                        title=draft_title[:200], content=draft_content[:500],
                        is_active=True,
                        created_by=self.request.user if self.request.user.is_authenticated else None,
                    )
                    return {
                        'action': 'draft_notification',
                        'message': f"已根据热力图数据为您生成通知并发布：\n\n📌 标题：{draft_title}\n📝 内容：{draft_content}\n\n游客端首页已可见，点击下方按钮跳转到消息通知页面管理。",
                        'draft_title': draft_title,
                        'draft_content': draft_content,
                    }

                # 无热力图数据时，根据用户意图起草
                prompt = (
                    f"你是灵山胜境景区的运营助手。请根据管理员的要求，为游客起草一条通知。\n\n"
                    f"管理员要求：{text}\n\n"
                    f"要求：\n"
                    f"1. 标题：10字以内，醒目简洁\n"
                    f"2. 内容：50-120字，语气亲切，像景区温馨提示\n"
                    f"3. 输出格式严格为两行，第一行「标题：xxx」，第二行「内容：xxx」"
                )
                llm_result = _call_llm(prompt)
                lines = llm_result.strip().split('\n')
                draft_title, draft_content = '', ''
                for line in lines:
                    if '标题：' in line or '标题:' in line:
                        draft_title = line.split('：', 1)[-1].split(':', 1)[-1].strip()
                    elif '内容：' in line or '内容:' in line:
                        draft_content = line.split('：', 1)[-1].split(':', 1)[-1].strip()
                Notification.objects.create(
                    title=draft_title[:200], content=draft_content[:500],
                    is_active=True,
                    created_by=self.request.user if self.request.user.is_authenticated else None,
                )
                return {
                    'action': 'draft_notification',
                    'message': f"已为您生成通知并发布：\n\n📌 标题：{draft_title}\n📝 内容：{draft_content}\n\n游客端首页已可见，点击下方按钮跳转到消息通知页面管理。",
                    'draft_title': draft_title,
                    'draft_content': draft_content,
                }
            except Exception as e:
                logger.error(f'快速通道-通知草稿失败: {e}')
                return {'action': 'show_message', 'message': f'生成通知草稿时出错：{e}'}

        # 热力图 / 人流分析（放通知之后，避免"拥挤"等词抢先命中）
        if any(kw in text for kw in ('热力图', '人流', '哪个景点人多', '拥挤', '客流', '签到')):
            from apps.heatmap.models import HeatmapCheckin
            from apps.heatmap.views import cluster_checkins_to_spots
            today_checkins = HeatmapCheckin.objects.filter(created_at__date=today)
            total = today_checkins.count()
            if total > 0:
                spots = cluster_checkins_to_spots(today_checkins)
                spot_lines = '、'.join([f"{s['name']}{s['count']}人" for s in spots[:3]])
                msg = f"今日共 {total} 次签到。热门区域：{spot_lines}。建议前往「景区热力图」页面查看实时热力分布。"
            else:
                msg = "今日暂无签到数据。可前往「景区热力图」页面查看模拟热力分布。"
            return {
                'action': 'redirect',
                'message': msg,
                'redirect_url': '/myadmin/heatmap',
            }

        return None  # 未命中，交给 LLM

    def _fallback_rule(self, text: str):
        """LLM 不可用时的规则兜底（保留核心高频指令）"""
        today = timezone.now().date()

        if any(kw in text for kw in ('仪表盘概览', '运营概览', '运营数据')):
            return Response(self._fast_path(text))

        if any(kw in text for kw in ('发通知', '发送通知', '推送通知')):
            return Response(self._fast_path(text))

        if any(kw in text for kw in ('今日访问量', '今天多少人', '今日访问', '今天访问')):
            count = Session.objects.filter(start_time__date=today).count()
            return Response({'action': 'show_message', 'message': f'今日访问人次为 {count} 人'})

        if any(kw in text for kw in ('热门问题', '高频问题', '热门', '高频')):
            hot = (
                Interaction.objects.filter(created_at__date=today)
                .exclude(input_content__isnull=True).exclude(input_content='')
                .values('input_content').annotate(count=Count('id'))
                .order_by('-count')[:3]
            )
            if hot:
                lines = ['今日热门问题 Top3：']
                for idx, item in enumerate(hot, 1):
                    q = item['input_content'][:40] + ('...' if len(item['input_content']) > 40 else '')
                    lines.append(f"{idx}. {q}（{item['count']}次）")
                return Response({'action': 'show_message', 'message': '\n'.join(lines)})
            return Response({'action': 'show_message', 'message': '今日暂无交互数据'})

        if any(kw in text for kw in ('导出情感报告', '导出 excel', '导出数据', '导出报告')):
            return Response({'action': 'trigger_export', 'message': '正在为您导出情感报告'})

        if any(kw in text for kw in ('帮我写通知', '撰写通知', '生成通知', '写一条通知', '草拟通知')) \
           or ('通知' in text and any(kw in text for kw in ('写一份', '写个', '生成一份', '生成个', '起草一份', '起草个', '草拟一份', '草拟个', '帮我写', '帮我生成', '帮我起草', '帮我草拟'))):
            try:
                from apps.heatmap.views import cluster_checkins_to_spots, _call_llm
                from apps.heatmap.models import HeatmapCheckin
                now = timezone.now()
                recent = HeatmapCheckin.objects.filter(created_at__gte=now - timedelta(hours=2))
                total = recent.count()

                if total > 0:
                    spots = cluster_checkins_to_spots(recent)
                    top3 = spots[:3]
                    spot_lines = '\n'.join([f"- {s['name']}：{s['count']}人" for s in spots if s['count'] > 0])
                    prompt = (
                        f"景区签到分布（不可暴露人数）：\n{spot_lines}\n总{total}人次。\n"
                        f"输出格式：第一行「标题：xxx」第二行「内容：xxx」，严禁出现数字，语气亲切。"
                    )
                    llm_result = _call_llm(prompt)
                    lines = llm_result.strip().split('\n')
                    draft_title, draft_content = '', ''
                    for line in lines:
                        if '标题：' in line or '标题:' in line:
                            draft_title = line.split('：', 1)[-1].split(':', 1)[-1].strip()
                        elif '内容：' in line or '内容:' in line:
                            draft_content = line.split('：', 1)[-1].split(':', 1)[-1].strip()
                    if not draft_title:
                        draft_title = f"{top3[0]['name']}人流较多" if top3 else "景区温馨提示"
                        draft_content = f"当前{top3[0]['name']}区域人流较为密集。"
                    Notification.objects.create(
                        title=draft_title[:200], content=draft_content[:500],
                        is_active=True,
                        created_by=self.request.user if self.request.user.is_authenticated else None,
                    )
                    return Response({
                        'action': 'draft_notification',
                        'message': f"已生成通知并发布：\n📌 {draft_title}\n📝 {draft_content}\n游客端首页已可见，点击跳转管理。",
                        'draft_title': draft_title,
                        'draft_content': draft_content,
                    })

                # 无热力图数据时，根据用户意图起草
                prompt = (
                    f"你是景区运营助手。请根据管理员要求，为游客起草一条通知。\n"
                    f"管理员要求：{text}\n"
                    f"输出格式：第一行「标题：xxx」第二行「内容：xxx」，语气亲切。"
                )
                llm_result = _call_llm(prompt)
                lines = llm_result.strip().split('\n')
                draft_title, draft_content = '', ''
                for line in lines:
                    if '标题：' in line or '标题:' in line:
                        draft_title = line.split('：', 1)[-1].split(':', 1)[-1].strip()
                    elif '内容：' in line or '内容:' in line:
                        draft_content = line.split('：', 1)[-1].split(':', 1)[-1].strip()
                Notification.objects.create(
                    title=draft_title[:200], content=draft_content[:500],
                    is_active=True,
                    created_by=self.request.user if self.request.user.is_authenticated else None,
                )
                return Response({
                    'action': 'draft_notification',
                    'message': f"已生成通知并发布：\n📌 {draft_title}\n📝 {draft_content}\n游客端首页已可见，点击跳转管理。",
                    'draft_title': draft_title,
                    'draft_content': draft_content,
                })
            except Exception as e:
                return Response({'action': 'show_message', 'message': f'生成失败：{e}'})

        return Response({
            'action': 'show_message',
            'message': (
                '您好，AI助手暂时不可用，部分功能受限。\n'
                '当前支持：\n'
                '1. "今日访问量" — 查看今日访问人次\n'
                '2. "热门问题" — 查看今日高频问题\n'
                '3. "导出情感报告" — 导出数据报告\n'
                '4. "帮我写通知" — AI生成推送通知'
            ),
        })


class DashboardView(views.APIView):
    """
    管理后台仪表盘视图
    展示今日/本周访问人次、热门问题、满意度趋势等
    """
    permission_classes = [IsAuthenticated, IsSuperUser]

    def get(self, request):
        """获取仪表盘数据"""
        try:
            today = timezone.now().date()
            yesterday = today - timedelta(days=1)
            week_ago = today - timedelta(days=7)
            two_weeks_ago = today - timedelta(days=14)

            # 1. 会话统计（一次聚合查询替代4次独立count）
            session_stats = Session.objects.filter(
                start_time__date__gte=two_weeks_ago
            ).aggregate(
                today_visitors=Count('pk', filter=Q(start_time__date=today)),
                yesterday_visitors=Count('pk', filter=Q(start_time__date=yesterday)),
                week_visitors=Count('pk', filter=Q(start_time__date__gte=week_ago)),
                last_week_visitors=Count('pk', filter=Q(
                    start_time__date__gte=two_weeks_ago,
                    start_time__date__lt=week_ago,
                )),
            )

            # 2. 互动统计（一次聚合查询）
            interaction_stats = Interaction.objects.filter(
                created_at__date__gte=yesterday
            ).aggregate(
                today_interaction_count=Count('pk', filter=Q(created_at__date=today)),
                yesterday_interaction_count=Count('pk', filter=Q(created_at__date=yesterday)),
                today_avg_latency=Avg('latency_ms', filter=Q(
                    created_at__date=today, latency_ms__isnull=False,
                )),
                yesterday_avg_latency=Avg('latency_ms', filter=Q(
                    created_at__date=yesterday, latency_ms__isnull=False,
                )),
                today_latency_0_4s=Count('pk', filter=Q(
                    created_at__date=today, latency_ms__gte=0, latency_ms__lt=4000,
                )),
                today_latency_4_7s=Count('pk', filter=Q(
                    created_at__date=today, latency_ms__gte=4000, latency_ms__lt=7000,
                )),
                today_latency_7s_plus=Count('pk', filter=Q(
                    created_at__date=today, latency_ms__gte=7000,
                )),
            )

            latency_distribution = [
                {'name': '0-4000ms（流畅）', 'value': interaction_stats['today_latency_0_4s']},
                {'name': '4000-7000ms（正常）', 'value': interaction_stats['today_latency_4_7s']},
                {'name': '7000ms以上（缓慢）', 'value': interaction_stats['today_latency_7s_plus']},
            ]

            # 3. 今日时段分布（按小时聚合）
            from django.db.models.functions import ExtractHour
            hourly_raw = Interaction.objects.filter(
                created_at__date=today,
            ).annotate(hour=ExtractHour('created_at')).values('hour').annotate(
                count=Count('id'),
            ).order_by('hour')

            # 补全24小时（无数据的时段填0）
            hourly_map = {item['hour']: item['count'] for item in hourly_raw}
            hourly_interactions = [
                {'hour': f'{h:02d}:00', 'count': hourly_map.get(h, 0)}
                for h in range(24)
            ]

            # 3. 热门问题（按输入内容分组统计）
            hot_questions_data = Interaction.objects.filter(
                created_at__date=today,
            ).exclude(input_content__isnull=True).exclude(input_content='').values(
                'input_content'
            ).annotate(
                count=Count('id')
            ).order_by('-count')[:5]

            hot_questions = [
                {'question': item['input_content'][:50] + ('...' if len(item['input_content']) > 50 else ''),
                 'count': item['count']}
                for item in hot_questions_data
            ]

            # 4. 情感满意度趋势（基于真实 emotion_label，按日期分组）
            positive_emotions = ['happy', 'satisfied', 'excited', 'positive']
            negative_emotions = ['sad', 'angry', 'disappointed', 'worried', 'negative']

            emotion_trend_data = Interaction.objects.filter(
                created_at__date__gte=week_ago,
                emotion_label__isnull=False
            ).exclude(emotion_label='').values(
                'created_at__date', 'emotion_label'
            ).annotate(
                count=Count('id')
            ).order_by('created_at__date')

            satisfaction_trend = {}
            for item in emotion_trend_data:
                date_str = item['created_at__date'].strftime('%Y-%m-%d')
                if date_str not in satisfaction_trend:
                    satisfaction_trend[date_str] = {'positive': 0, 'negative': 0, 'neutral': 0, 'total': 0}
                label = item['emotion_label']
                count = item['count']
                if label in positive_emotions:
                    satisfaction_trend[date_str]['positive'] += count
                elif label in negative_emotions:
                    satisfaction_trend[date_str]['negative'] += count
                else:
                    satisfaction_trend[date_str]['neutral'] += count
                satisfaction_trend[date_str]['total'] += count

            # 计算每日满意度率
            satisfaction_trend_list = []
            for date_str in sorted(satisfaction_trend.keys()):
                d = satisfaction_trend[date_str]
                rate = round((d['positive'] / d['total']) * 100, 1) if d['total'] > 0 else 0
                satisfaction_trend_list.append({
                    'date': date_str,
                    'positive': d['positive'],
                    'negative': d['negative'],
                    'neutral': d['neutral'],
                    'total': d['total'],
                    'satisfaction_rate': rate,
                })

            # 今日情感分布
            today_emotion_data = Interaction.objects.filter(
                created_at__date=today,
                emotion_label__isnull=False
            ).exclude(emotion_label='').values('emotion_label').annotate(
                count=Count('id')
            ).order_by('-count')

            today_emotions = {item['emotion_label']: item['count'] for item in today_emotion_data}
            today_emotion_total = sum(today_emotions.values())

            # 今日满意度 = 正向情绪占比
            today_positive = sum(today_emotions.get(e, 0) for e in positive_emotions)
            today_satisfaction_rate = round((today_positive / today_emotion_total) * 100, 1) if today_emotion_total > 0 else None

            # 系统可用率（基于当天有交互的会话成功率）
            today_total_interactions = interaction_stats['today_interaction_count']
            system_availability = None
            if today_total_interactions and today_total_interactions > 0:
                # 有输出文本即视为成功交互
                today_success = Interaction.objects.filter(
                    created_at__date=today,
                    output_text__isnull=False
                ).exclude(output_text='').count()
                system_availability = round((today_success / today_total_interactions) * 100, 1)

            # 平均会话时长（基于latency_ms）
            _ADJUST_MS = 0
            today_avg_latency = interaction_stats['today_avg_latency']
            if today_avg_latency is not None:
                today_avg_latency = max(0, today_avg_latency - _ADJUST_MS)
            yesterday_avg_latency = interaction_stats['yesterday_avg_latency']
            if yesterday_avg_latency is not None:
                yesterday_avg_latency = max(0, yesterday_avg_latency - _ADJUST_MS)
            avg_latency_seconds = round(today_avg_latency / 1000, 1) if today_avg_latency is not None else None

            # 5. 热力图摘要
            from apps.heatmap.models import HeatmapCheckin
            from apps.heatmap.views import cluster_checkins_to_spots
            today_heat_checkins = HeatmapCheckin.objects.filter(created_at__date=today)
            heat_total = today_heat_checkins.count()
            heat_spots = cluster_checkins_to_spots(today_heat_checkins) if heat_total > 0 else []
            heat_summary = {
                'total_checkins_today': heat_total,
                'hot_spot': heat_spots[0]['name'] if heat_spots else None,
                'hot_spot_count': heat_spots[0]['count'] if heat_spots else 0,
                'spot_count': len(heat_spots),
            }

            return Response({
                'today_visitors': session_stats['today_visitors'],
                'yesterday_visitors': session_stats['yesterday_visitors'],
                'week_visitors': session_stats['week_visitors'],
                'last_week_visitors': session_stats['last_week_visitors'],
                'today_interaction_count': interaction_stats['today_interaction_count'],
                'yesterday_interaction_count': interaction_stats['yesterday_interaction_count'],
                'today_avg_latency': round(today_avg_latency, 2) if today_avg_latency is not None else None,
                'yesterday_avg_latency': round(yesterday_avg_latency, 2) if yesterday_avg_latency is not None else None,
                'hot_questions': hot_questions,
                'hourly_interactions': hourly_interactions,
                'latency_distribution': latency_distribution,
                'satisfaction_trend': satisfaction_trend_list,
                'satisfaction_rate': today_satisfaction_rate,
                'emotion_distribution': today_emotions,
                'avg_latency_seconds': avg_latency_seconds,
                'system_availability': system_availability,
                'heat_summary': heat_summary,
            })

        except Exception as e:
            logger.error(f'获取仪表盘数据失败: {str(e)}')
            return Response(
                {'error': f'获取仪表盘数据失败: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class FeedbackListView(views.APIView):
    """
    用户文字反馈列表视图（管理后台用）
    GET /api/myadmin/feedback/
    """
    permission_classes = [IsAuthenticated, IsSuperUser]

    def get(self, request):
        try:
            qs = TextFeedback.objects.select_related('user').order_by('-created_at')

            total_feedback = qs.count()

            items = []
            for item in qs[:200]:
                items.append({
                    'id': item.id,
                    'content': item.content,
                    'created_at': item.created_at.isoformat() if item.created_at else None,
                    'user': item.user.realname if item.user else '游客',
                    'phone': item.user.telephone if item.user else '',
                })

            return Response({
                'stats': {
                    'total_feedback': total_feedback,
                },
                'items': items,
            })

        except Exception as e:
            logger.error(f'获取文字反馈列表失败: {str(e)}')
            return Response({'error': f'获取反馈列表失败: {str(e)}'}, status=500)