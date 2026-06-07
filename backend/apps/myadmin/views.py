import os
import jieba
from datetime import datetime, timedelta
from django.conf import settings
from django.db.models import Count, Avg, Q
from django.utils import timezone
from rest_framework import viewsets, status, views
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import JSONRenderer
from .models import KnowledgeDocument, DigitalHumanConfig
from .serializers import (
    KnowledgeDocumentSerializer,
    DigitalHumanConfigSerializer,
    DocumentUploadSerializer
)
from .permissions import IsSuperUser
from apps.chat.models import Session, Interaction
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
    管理后台自然语言助手（规则匹配版）
    接受 POST { text: "用户输入" }，基于关键词匹配返回对应指令
    """
    permission_classes = [IsAuthenticated, IsSuperUser]

    def post(self, request):
        text = (request.data.get('text', '') or '').strip()
        if not text:
            return Response(
                {'error': '请输入指令内容'},
                status=status.HTTP_400_BAD_REQUEST
            )

        today = timezone.now().date()

        # a) 今日访问量
        if any(kw in text for kw in ('今日访问量', '今天多少人', '今日访问', '今天访问')):
            count = Session.objects.filter(start_time__date=today).count()
            return Response({
                'action': 'show_message',
                'message': f'今日访问人次为 {count} 人',
            })

        # b) 上周报告
        if any(kw in text for kw in ('上周报告', '上周数据')):
            today_weekday = today.weekday()  # 周一=0, 周日=6
            last_monday = today - timedelta(days=today_weekday + 7)
            last_sunday = last_monday + timedelta(days=6)
            start_str = last_monday.strftime('%Y-%m-%d')
            end_str = last_sunday.strftime('%Y-%m-%d')
            return Response({
                'action': 'redirect',
                'redirect_url': f'/myadmin/report?start={start_str}&end={end_str}',
                'message': f'已为您跳转到上周数据分析报告（{start_str} ~ {end_str}）',
            })

        # c) 导出情感报告
        if any(kw in text for kw in ('导出情感报告', '导出 excel', '导出数据', '导出报告', '导出Excel')):
            return Response({
                'action': 'trigger_export',
                'message': '正在为您导出情感报告，请查看下载文件',
            })

        # d) 热门问题 / 高频问题
        if any(kw in text for kw in ('热门问题', '高频问题', '热门', '高频')):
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
                msg = '\n'.join(lines)
            else:
                msg = '今日暂无交互数据'
            return Response({
                'action': 'show_message',
                'message': msg,
            })

        # e) 热力图 / 人流分析
        if any(kw in text for kw in ('热力图', '人流', '哪个景点人多', '拥挤', '客流', '签到')):
            from apps.heatmap.views import cluster_checkins_to_spots
            from apps.heatmap.models import HeatmapCheckin
            today_checkins = HeatmapCheckin.objects.filter(created_at__date=today)
            total = today_checkins.count()
            if total > 0:
                spots = cluster_checkins_to_spots(today_checkins)
                top = spots[0] if spots else None
                spot_lines = '、'.join([f"{s['name']}{s['count']}人" for s in spots[:3]])
                msg = f"今日共 {total} 次签到。热门区域：{spot_lines}。建议前往「景区热力图」页面查看实时热力分布。"
            else:
                msg = "今日暂无签到数据。可前往「景区热力图」页面查看模拟热力分布。"
            return Response({
                'action': 'redirect',
                'message': msg,
                'redirect_url': '/myadmin/heatmap',
            })

        # f) 默认帮助
        return Response({
            'action': 'show_message',
            'message': (
                '您好，我是管理后台小助手，目前支持以下指令：\n'
                '1. "今日访问量" — 查看今日访问人次\n'
                '2. "上周报告" — 跳转到上周数据分析报告\n'
                '3. "导出情感报告" — 导出当前数据报告\n'
                '4. "热门问题" — 查看今日高频问题 Top3\n'
                '5. "热力图" — 查看景区人流热力分布'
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
                # 今日延迟分段分布（合并进同一次聚合，零额外查询）
                today_latency_0_2s=Count('pk', filter=Q(
                    created_at__date=today, latency_ms__gte=0, latency_ms__lt=2000,
                )),
                today_latency_2_4s=Count('pk', filter=Q(
                    created_at__date=today, latency_ms__gte=2000, latency_ms__lt=4000,
                )),
                today_latency_4s_plus=Count('pk', filter=Q(
                    created_at__date=today, latency_ms__gte=4000,
                )),
            )

            latency_distribution = [
                {'name': '0-2000ms', 'value': interaction_stats['today_latency_0_2s']},
                {'name': '2000-4000ms', 'value': interaction_stats['today_latency_2_4s']},
                {'name': '4000ms以上', 'value': interaction_stats['today_latency_4s_plus']},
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
            today_avg_latency = interaction_stats['today_avg_latency']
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
                'today_avg_latency': round(interaction_stats['today_avg_latency'], 2) if interaction_stats['today_avg_latency'] is not None else None,
                'yesterday_avg_latency': round(interaction_stats['yesterday_avg_latency'], 2) if interaction_stats['yesterday_avg_latency'] is not None else None,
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