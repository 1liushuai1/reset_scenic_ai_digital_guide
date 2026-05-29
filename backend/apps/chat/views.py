import json
import time
import sys
from pathlib import Path
from typing import Optional
from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from .models import Session, Interaction
from cache_service import cache_service
import requests as http_requests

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


# ═══════════════════════════════════════════════════════════════
# 会话超时判断
# ═══════════════════════════════════════════════════════════════

SESSION_TIMEOUT_MINUTES = 30


def _get_active_session(session_id):
    """
    获取可用会话，自动处理超时与复活。
    返回: (session, error_type)
      - session: Session对象 或 None
      - error_type: None(成功) | 'not_found' | 'expired'
    """
    from datetime import timedelta
    try:
        session = Session.objects.select_for_update().get(id=session_id)
    except Session.DoesNotExist:
        return None, 'not_found'

    now = timezone.now()

    if session.status == 'active':
        idle_time = now - session.last_active
        if idle_time < timedelta(minutes=SESSION_TIMEOUT_MINUTES):
            # 活跃中，直接返回
            return session, None
        # 超时：检查 24h 复活窗口
        if idle_time > timedelta(hours=24):
            session.end_session()
            return None, 'expired'
        # 30分钟~24小时之间：静默复活
        session.last_active = now
        session.save(update_fields=['last_active'])
        return session, None

    # 已结束的会话：24小时内可复活
    ended_at = session.end_time or now
    if now > ended_at + timedelta(hours=24):
        return None, 'expired'

    # 复活会话
    session.status = 'active'
    session.last_active = now
    session.end_time = None
    session.save(update_fields=['status', 'last_active', 'end_time'])
    print(f"[会话] 复活: {session_id} (结束于 {ended_at.isoformat()})")
    return session, None


@require_http_methods(["POST"])
def start_session(request):
    """
    开始一个新的聊天会话
    POST 请求，无需参数
    返回: {"session_id": "session_id"}
    """
    try:
        from django.utils import timezone

        # 创建会话，user 为当前用户（如果已登录）或 None
        user = request.user if request.user.is_authenticated else None

        # 允许多会话并存，但最多10个活跃会话，超过则结束最久未活跃的
        # 仅登录用户限制最多5个活跃会话；游客无用户标识，不作全局限制
        if user:
            active_qs = Session.objects.filter(user=user, status='active')
            if active_qs.count() >= 5:
                oldest = active_qs.order_by('last_active').first()
                oldest.end_session()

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

        # 验证会话是否存在（自动处理超时）
        session, err = _get_active_session(session_id)
        if not session:
            if err == 'expired':
                return JsonResponse({'error': '会话已过期，请开新对话'}, status=404)
            return JsonResponse({'error': '会话不存在、已过期或已结束'}, status=404)

        # 从缓存获取 Q&A（防穿透 + 随机 TTL 防雪崩）
        cache_start = time.time()
        cache_hit = False
        cache_key = cache_service.make_key_md5("qa", question.strip()) if question else "qa:empty"
        cached_answer = cache_service.get(cache_key)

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

            # 获取会话历史作为对话上下文（最近10轮）
            history = list(
                session.interactions
                .order_by('created_at')
                .values('input_content', 'output_text')[:15]
            )
            history = [{"question": h["input_content"], "answer": h["output_text"]} for h in history]

            if rag_service is None:
                answer = "RAG 服务暂不可用，请稍后再试。"
            else:
                try:
                    rag = rag_service.get_rag_service()
                    answer = rag.answer_question(question, history=history)
                    from_rag = True
                except Exception as e:
                    answer = f"处理问题时出错: {str(e)}"

            rag_end = time.time()
            latency_ms = int((rag_end - rag_start) * 1000)
            print(f"[性能] RAG 服务调用总耗时: {rag_end - rag_start:.2f}s")

            # 仅缓存 RAG 成功返回的答案，避免错误/兜底消息污染缓存
            if from_rag and answer:
                cache_service.set(cache_key, answer, timeout=3600)
                print(f"[性能] 答案已缓存，键: {cache_key}")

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

        # 更新会话最后活跃时间
        from django.utils import timezone
        session.last_active = timezone.now()
        session.save(update_fields=['last_active'])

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


# ═══════════════════════════════════════════════════════════════
# Flask TTS 调用（后台线程 → 本地 Edge-TTS）
# ═══════════════════════════════════════════════════════════════

FLASK_TTS_URL = "http://127.0.0.1:5000/api/tts"


def _call_flask_tts(text: str) -> Optional[str]:
    """调用 Flask Edge-TTS 端点，返回 audio_url 或 None"""
    try:
        resp = http_requests.post(FLASK_TTS_URL,
            json={"text": text}, timeout=30)
        try:
            data = resp.json()
        except ValueError:
            print(f"[TTS] 收到非JSON响应: {resp.status_code} {resp.text[:100]}")
            return None
        if data.get("success"):
            return data["audio_url"]
    except http_requests.RequestException as e:
        print(f"[TTS] Flask 连接失败: {e}")
    except Exception as e:
        print(f"[TTS] 未知错误: {e}")
    return None


# ═══════════════════════════════════════════════════════════════
# SSE 流式聊天 + 句级 Edge-TTS 并行
# ═══════════════════════════════════════════════════════════════

@csrf_exempt
def stream_chat(request):
    """
    SSE 流式聊天端点（纯文本流式，TTS 由前端全文合成）:
      RAG 检索 → DeepSeek 流式生成 → 逐 token SSE 推送

    POST JSON: {"question": "...", "session_id": "..."}
    Response: text/event-stream
      data: {"type": "text", "token": "灵"}
      data: [DONE]
    """
    total_start = time.time()

    try:
        raw_body = request.body
        try:
            raw_body = raw_body.decode("utf-8")
        except (UnicodeDecodeError, LookupError):
            raw_body = raw_body.decode("utf-8", errors="replace")
        data = json.loads(raw_body)
        question = data.get("question", "").strip()
        session_id = data.get("session_id", "")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "无效的 JSON"}, status=400)

    if not question:
        return JsonResponse({"error": "缺少 question"}, status=400)
    if not session_id:
        return JsonResponse({"error": "缺少 session_id"}, status=400)

    # 验证会话是否存在（自动处理超时）
    session, err = _get_active_session(session_id)
    if not session:
        if err == 'expired':
            return JsonResponse({"error": "会话已过期，请开新对话"}, status=404)
        return JsonResponse({"error": "会话不存在、已过期或已结束"}, status=404)

    cache_key = cache_service.make_key_md5("qa", question.strip())

    return StreamingHttpResponse(
        _independent_stream_generator(session.id, question, cache_key, total_start),
        content_type="text/event-stream"
    )


def _independent_stream_generator(session_id: str, question: str, cache_key: str, total_start: float):
    """
    完全独立的 SSE 流式生成器。
    只接收原始值参数，内部重新查询所有数据，零闭包引用，彻底避免多线程竞态。
    """
    full_text = ""

    # 生成器内部重新查询 session，不依赖外层 ORM 对象
    try:
        session = Session.objects.get(id=session_id)
    except Session.DoesNotExist:
        yield f"data: {json.dumps({'error': '会话不存在'}, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"
        return

    # 更新活跃时间
    session.last_active = timezone.now()
    session.save(update_fields=["last_active"])

    try:
        # --- 第1步: Redis 缓存 ---
        cached_answer = cache_service.get(cache_key)
        if cached_answer:
            print(f"[流式] 缓存命中: '{cached_answer[:30]}...'")
            for char in cached_answer:
                full_text += char
                yield f"data: {json.dumps({'type': 'text', 'token': char}, ensure_ascii=False)}\n\n"
            if full_text:
                inter = Interaction.objects.create(
                    session=session,
                    input_type="text",
                    input_content=question,
                    output_text=full_text,
                    emotion_label=label_emotion(question),
                )
                yield f"data: {json.dumps({'type': 'meta', 'interaction_id': inter.id}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
            return

        # --- 第2步: LLM 流式生成 ---
        yield ": searching\n\n"
        llm_start = time.time()
        first_token_time = None
        print("[流式] LLM 流式生成启动...")

        history_qs = list(
            session.interactions
            .order_by('created_at')
            .values('input_content', 'output_text')[:15]
        )
        history = [{"question": h["input_content"], "answer": h["output_text"]} for h in history_qs]

        for token in rag_stream_answer(question, history=history):
            if first_token_time is None:
                first_token_time = time.time()
                print(f"[流式] 首 token: {(first_token_time - llm_start) * 1000:.0f}ms")

            full_text += token
            yield f"data: {json.dumps({'type': 'text', 'token': token}, ensure_ascii=False)}\n\n"

        llm_end = time.time()
        print(f"[流式] LLM 完成: {llm_end - llm_start:.1f}s")

        # --- 保存 ---
        if full_text:
            inter = Interaction.objects.create(
                session=session,
                input_type="text",
                input_content=question,
                output_text=full_text,
                emotion_label=label_emotion(question),
            )
            cache_service.set(cache_key, full_text, timeout=3600)
            yield f"data: {json.dumps({'type': 'meta', 'interaction_id': inter.id}, ensure_ascii=False)}\n\n"

        yield "data: [DONE]\n\n"

        session.last_active = timezone.now()
        session.save(update_fields=["last_active"])

        total_end = time.time()
        print(f"[流式] 全链路: {total_end - total_start:.1f}s")

    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"[流式] 异常: {e}")
        yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"
        if full_text:
            try:
                inter = Interaction.objects.create(
                    session=session,
                    input_type="text",
                    input_content=question,
                    output_text=full_text,
                    emotion_label=label_emotion(question),
                )
                session.last_active = timezone.now()
                session.save(update_fields=["last_active"])
                yield f"data: {json.dumps({'type': 'meta', 'interaction_id': inter.id}, ensure_ascii=False)}\n\n"
            except Exception:
                pass
        yield "data: [DONE]\n\n"


def rag_stream_answer(question: str, history: list = None):
    """RAG 流式回答的便捷包装"""
    if rag_service is None:
        yield "RAG 服务暂不可用。"
        return
    try:
        rag = rag_service.get_rag_service()
        yield from rag.stream_answer(question, history=history)
    except Exception as e:
        print(f"[流式] RAG 流式失败: {e}")
        yield f"抱歉，回答生成失败: {e}"


@csrf_exempt
def chat_history(request):
    """
    获取用户最近 N 条历史记录（跨会话）
    GET: /api/chat/history/?limit=15
    返回: {interactions: [{id, question, answer, created_at}, ...]}
    """
    if request.method != 'GET':
        return JsonResponse({'error': '仅支持 GET 请求'}, status=405)

    limit = min(int(request.GET.get('limit', 15)), 50)
    user = request.user if request.user.is_authenticated else None
    session_id = request.GET.get('session_id', '')

    qs = Interaction.objects.all()
    if session_id:
        qs = qs.filter(session_id=session_id)
    elif user:
        qs = qs.filter(session__user=user)
    else:
        return JsonResponse({'interactions': []})

    interactions = qs.select_related('session').order_by('-created_at')[:limit]

    history = []
    for item in reversed(list(interactions)):
        history.append({
            'id': item.id,
            'question': item.input_content,
            'answer': item.output_text,
            'emotion': item.emotion_label,
            'feedback': item.feedback,
            'created_at': item.created_at.isoformat() if item.created_at else None,
        })

    return JsonResponse({'interactions': history})


@csrf_exempt
def chat_feedback(request):
    """
    用户对交互记录进行反馈（点赞/踩/取消）
    POST: /api/chat/feedback/
    JSON: {"interaction_id": "xxx", "feedback": "like|dislike|cancel"}
    """
    if request.method != 'POST':
        return JsonResponse({'error': '仅支持 POST 请求'}, status=405)

    try:
        data = json.loads(request.body.decode('utf-8'))
        interaction_id = data.get('interaction_id', '')
        feedback_val = data.get('feedback', '')
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': '无效的 JSON 数据'}, status=400)

    if not interaction_id:
        return JsonResponse({'error': '缺少 interaction_id 参数'}, status=400)
    if feedback_val not in ('like', 'dislike', 'cancel'):
        return JsonResponse({'error': 'feedback 参数无效，可选值: like, dislike, cancel'}, status=400)

    try:
        interaction = Interaction.objects.select_related('session').get(id=interaction_id)
    except Interaction.DoesNotExist:
        return JsonResponse({'error': '交互记录不存在'}, status=404)

    # 权限校验：只能修改自己的交互记录的反馈
    if request.user.is_authenticated and interaction.session.user != request.user:
        return JsonResponse({'error': '无权操作此记录'}, status=403)
    if not request.user.is_authenticated and interaction.session.user is not None:
        return JsonResponse({'error': '无权操作此记录'}, status=403)

    if feedback_val == 'cancel':
        interaction.feedback = None
    else:
        interaction.feedback = feedback_val
    interaction.save(update_fields=['feedback'])

    return JsonResponse({'success': True})


@csrf_exempt
def session_list(request):
    """
    获取用户的会话列表（按时间倒序，带最近一条交互摘要）
    GET: /api/chat/sessions/?limit=20
    """
    if request.method != 'GET':
        return JsonResponse({'error': '仅支持 GET 请求'}, status=405)

    limit = min(int(request.GET.get('limit', 10)), 50)
    user = request.user if request.user.is_authenticated else None

    if not user:
        return JsonResponse({'sessions': []})

    from django.db.models import Count, Subquery, OuterRef

    sessions = Session.objects.filter(user=user).annotate(
        interaction_count=Count('interactions'),
        last_question_text=Subquery(
            Interaction.objects.filter(session=OuterRef('pk'))
            .order_by('-created_at')
            .values('input_content')[:1]
        ),
    ).order_by('-last_active')[:limit]

    result = []
    for s in sessions:
        last_q = s.last_question_text or ''
        result.append({
            'id': s.id,
            'start_time': s.start_time.isoformat() if s.start_time else None,
            'last_active': s.last_active.isoformat() if s.last_active else None,
            'status': s.status,
            'interaction_count': s.interaction_count,
            'last_question': (last_q[:50] + '...') if len(last_q) > 50 else last_q,
        })

    return JsonResponse({'sessions': result})
