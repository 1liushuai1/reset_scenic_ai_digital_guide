import json
import time
import sys
from pathlib import Path
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.core.cache import cache
from .models import Session, Interaction

# ========== 情感打标 ==========

POSITIVE_WORDS = ["好", "优秀", "满意", "不错", "喜欢", "赞", "友好", "清晰", "感谢", "开心", "推荐"]
NEGATIVE_WORDS = ["差", "烂", "无语", "失望", "不好", "卡顿", "错误", "慢", "坑", "遗憾", "糟糕"]


def label_emotion(text):
    """
    基于关键词匹配的情感打标。
    参数:
        text: 用户输入文本（可能为 None 或空字符串）
    返回:
        'positive' / 'negative' / 'neutral' / None（当输入为空时）
    """
    if not text or not text.strip():
        return None

    pos_count = sum(text.count(w) for w in POSITIVE_WORDS)
    neg_count = sum(text.count(w) for w in NEGATIVE_WORDS)

    if pos_count > neg_count:
        return 'positive'
    elif neg_count > pos_count:
        return 'negative'
    else:
        return 'neutral'

# 导入 rag_service（backend/ 目录）
_BACKEND_DIR = Path(__file__).resolve().parent.parent.parent  # apps/chat/views.py → backend/
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))
try:
    import rag_service
except ImportError as e:
    print(f"导入 rag_service 失败: {e}")
    rag_service = None


@require_http_methods(["POST"])
def start_session(request):
    """
    开始一个新的聊天会话
    GET 请求，无需参数
    返回: {"session_id": "session_id"}
    或许应该为POST？请求了一个会话，个人感觉POST
    """
    try:
        # 创建会话，user 为当前用户（如果已登录）或 None
        user = request.user if request.user.is_authenticated else None

        session = Session.objects.create(
            user=user,
            status='active'
        )

        return JsonResponse({
            'session_id': session.id
        }, status=201)

    except Exception as e:
        return JsonResponse({
            'error': f'创建会话失败: {str(e)}'
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def text_chat(request):
    """
    处理文本聊天请求
    POST 请求，JSON 格式: {"question": "...", "session_id": "..."}
    返回: {"answer": "...", "session_id": "session_id"}
    """
    try:
        total_start = time.time()
        # 解析请求体 JSON
        parse_start = time.time()
        try:
            data = json.loads(request.body.decode('utf-8'))
            question = data.get('question')
            session_id = data.get('session_id')
        except json.JSONDecodeError:
            return JsonResponse({'error': '无效的 JSON 数据'}, status=400)
        parse_end = time.time()
        print(f"[性能] 接收请求→解析参数: {parse_end - parse_start:.2f}s")

        # 验证必要参数
        if not question:
            return JsonResponse({'error': '缺少 question 参数'}, status=400)
        if not session_id:
            return JsonResponse({'error': '缺少 session_id 参数'}, status=400)

        # 验证会话是否存在
        try:
            session = Session.objects.get(id=session_id, status='active')
        except Session.DoesNotExist:
            return JsonResponse({'error': '会话不存在或已结束'}, status=404)

        # 从 Redis 获取缓存（如果有）
        cache_start = time.time()
        cache_hit = False
        cache_key = f"qa:{question.strip()}" if question else f"qa:empty"
        cached_answer = None
        try:
            cached_answer = cache.get(cache_key)
        except Exception as e:
            # Redis 连接失败，静默处理，继续无缓存模式
            print(f"[警告] Redis 缓存获取失败: {e}")

        cache_end = time.time()
        print(f"[性能] Redis 缓存检查: {cache_end - cache_start:.2f}s, 命中: {cached_answer is not None}")

        if cached_answer is not None:
            # 缓存命中
            cache_hit = True
            answer = cached_answer
            rag_start = rag_end = time.time()
            latency_ms = 0
            print(f"[性能] 缓存命中，跳过 RAG 调用")
        else:
            # 缓存未命中，调用 RAG 服务获取答案
            from_rag = False
            rag_start = time.time()

            if rag_service is None:
                answer = "RAG 服务暂不可用，请稍后再试。"
            else:
                try:
                    rag = rag_service.get_rag_service()
                    answer = rag.answer_question(question)
                    from_rag = True  # 只有 RAG 真正返回了结果才标记
                except Exception as e:
                    answer = f"处理问题时出错: {str(e)}"

            rag_end = time.time()
            latency_ms = int((rag_end - rag_start) * 1000)
            print(f"[性能] RAG 服务调用总耗时: {rag_end - rag_start:.2f}s")

            # 仅缓存 RAG 成功返回的答案，避免错误/兜底消息污染缓存
            if from_rag and answer:
                try:
                    cache.set(cache_key, answer, timeout=3600)
                    print(f"[性能] 答案已缓存，键: {cache_key}")
                except Exception as e:
                    print(f"[警告] Redis 缓存设置失败: {e}")

        # 创建交互记录
        save_start = time.time()
        interaction = Interaction.objects.create(
            session=session,
            input_type='text',
            input_content=question,
            output_text=answer,
            emotion_label=label_emotion(question),
            latency_ms=latency_ms
        )
        save_end = time.time()
        print(f"[性能] 保存 Interaction 记录: {save_end - save_start:.2f}s")

        total_end = time.time()
        print(f"[性能] text_chat 总耗时: {total_end - total_start:.2f}s")

        return JsonResponse({
            'answer': answer,
            'session_id': session_id,
            'interaction_id': interaction.id,
            'latency_ms': latency_ms
        })

    except Exception as e:
        return JsonResponse({
            'error': f'服务器内部错误: {str(e)}'
        }, status=500)


