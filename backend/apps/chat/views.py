import json
import logging
import re
import time
import sys
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from pathlib import Path
from django.db import transaction

logger = logging.getLogger(__name__)

from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from .models import Session, Interaction
from cache_service import cache_service

# ========== 情感打标 ==========

POSITIVE_WORDS = [
    "好", "优秀", "满意", "不错", "喜欢", "赞", "友好", "清晰", "感谢", "开心", "推荐",
    "棒", "美", "漂亮", "厉害", "专业", "热情", "详细", "周到", "方便", "实用",
    "有趣", "值得", "惊喜", "完美", "舒服", "贴心", "生动", "精彩", "太棒了",
    "很好", "非常好", "特别好", "真不错", "很喜欢", "好评",
]
NEGATIVE_WORDS = [
    "差", "烂", "无语", "失望", "不好", "卡顿", "错误", "慢", "坑", "遗憾", "糟糕",
    "敷衍", "无聊", "难听", "难用", "混乱", "太慢", "死机", "崩溃", "模糊",
    "听不懂", "不对", "不准", "骗人", "垃圾", "生气", "烦", "差评", "太差了",
    "不清楚", "不准确", "不合理", "不完整", "答非所问", "啰嗦",
]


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


# ========== P3: 语音→文本情感映射 ==========
# voice_emotion.py 输出两种格式：
#   emotion2vec → happy/sad/angry/surprised/worried/neutral (精细标签)
#   librosa 降级 → positive/negative/neutral (粗标签)
# 融合时通过此映射判断语音与文本是否"情感一致"。

VOICE_TO_TEXT_EMOTION = {
    # ---- emotion2vec 精细标签（与文本侧直接对应） ----
    'happy':      ['happy', 'excited', 'satisfied'],
    'sad':        ['sad', 'disappointed'],
    'angry':      ['angry'],
    'surprised':  ['surprised', 'excited', 'curious'],
    'worried':    ['worried', 'confused'],
    'neutral':    ['neutral', 'curious'],
    # ---- librosa 降级标签（粗标签→细标签） ----
    'positive':   ['happy', 'excited', 'satisfied', 'surprised'],
    'negative':   ['angry', 'sad', 'disappointed', 'worried', 'confused'],
}

# ========== 缓存过滤 ==========

FAILURE_KEYWORDS = ['失败', '暂不可用', '出错了']


def _is_failure_response(text: str) -> bool:
    """检测响应文本是否为失败/错误内容（避免缓存毒化）"""
    return any(kw in text for kw in FAILURE_KEYWORDS)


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
# 会话获取（永不过期，手动结束后可复活）
# ═══════════════════════════════════════════════════════════════


def _get_active_session(session_id, user=None):
    """
    获取可用会话（永不过期，手动结束后自动复活），并校验归属。
    参数:
        session_id: 会话ID
        user: 当前请求用户（None=匿名）
    返回: (session, error_type)
      - session: Session对象 或 None
      - error_type: None(成功) | 'not_found' | 'forbidden'
    """
    with transaction.atomic():
        try:
            session = Session.objects.select_for_update().get(id=session_id)
        except Session.DoesNotExist:
            return None, 'not_found'

        # 归属校验：登录用户的会话只允许本人访问
        if session.user is not None:
            if user is None or not user.is_authenticated:
                return None, 'forbidden'
            if session.user != user:
                return None, 'forbidden'

        # 如果已手动结束，自动复活
        if session.status != 'active':
            session.status = 'active'
            session.end_time = None
            session.last_active = timezone.now()
            session.save(update_fields=['status', 'last_active', 'end_time'])
            print(f"[会话] 复活: {session_id}")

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


# ═══════════════════════════════════════════════════════════════
# SSE 流式聊天 + 句级 Edge-TTS 并行
# ═══════════════════════════════════════════════════════════════

@csrf_exempt
def stream_chat(request):
    """
    SSE 流式聊天端点（纯文本流式，TTS 由前端全文合成）:
      RAG 检索 → Qwen3-Flash 流式生成 → 逐 token SSE 推送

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
        voice_emotion = data.get("voice_emotion")  # P3: 来自Flask的语音情感特征
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "无效的 JSON"}, status=400)

    if not question:
        return JsonResponse({"error": "缺少 question"}, status=400)
    if not session_id:
        return JsonResponse({"error": "缺少 session_id"}, status=400)

    # 验证会话是否存在且归属当前用户
    user = request.user if request.user.is_authenticated else None
    session, err = _get_active_session(session_id, user)
    if err == 'forbidden':
        return JsonResponse({"error": "无权访问此会话"}, status=403)
    if not session:
        return JsonResponse({"error": "会话不存在"}, status=404)

    cache_key = cache_service.make_key_md5("qa", question.strip())

    return StreamingHttpResponse(
        _independent_stream_generator(session.id, question, cache_key, total_start, voice_emotion),
        content_type="text/event-stream"
    )



_EMOJI_RE = re.compile(
    "["
    "\U0001F600-\U0001F64F"   # emoticons
    "\U0001F300-\U0001F5FF"   # symbols & pictographs
    "\U0001F680-\U0001F6FF"   # transport & map
    "\U0001F1E0-\U0001F1FF"   # flags
    "\U00002702-\U000027B0"   # dingbats
    "\U0001F900-\U0001F9FF"   # supplemental symbols
    "\U0001FA00-\U0001FA6F"   # chess symbols
    "\U0001FA70-\U0001FAFF"   # symbols extended-A
    "\U00002600-\U000027BF"   # misc symbols
    "\uFE00-\uFE0F"           # variation selectors
    "\u200D"                  # zero-width joiner
    "]+"
)


def _strip_emoji(text: str) -> str:
    return _EMOJI_RE.sub("", text).strip()


def _independent_stream_generator(session_id: str, question: str, cache_key: str, total_start: float, voice_emotion: dict = None):
    """
    完全独立的 SSE 流式生成器。
    只接收原始值参数，内部重新查询所有数据，零闭包引用，彻底避免多线程竞态。
    """
    full_text = ""
    sentiment = {"emotion": "neutral", "intensity": 0.5}  # 默认值，异常时回退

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
                char = _strip_emoji(char)
                if not char:
                    continue
                full_text += char
                yield f"data: {json.dumps({'type': 'text', 'token': char}, ensure_ascii=False)}\n\n"
            if full_text:
                inter = Interaction.objects.create(
                    session=session,
                    input_type="text",
                    input_content=question,
                    output_text=full_text,
                    emotion_label=label_emotion(question),
                    latency_ms=int((time.time() - total_start) * 1000),
                )
                yield f"data: {json.dumps({'type': 'meta', 'interaction_id': inter.id}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
            return

        # --- 第2步: 并行检索 + 情感分析 ---
        if rag_service is None:
            yield f"data: {json.dumps({'error': 'RAG 服务暂不可用'}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
            return

        rag = rag_service.get_rag_service()

        history_qs = list(
            session.interactions
            .order_by('created_at')
            .values('input_content', 'output_text')[:15]
        )
        history = [{"question": h["input_content"], "answer": h["output_text"]} for h in history_qs]

        # 并行：RAG检索 + LLM情感分析
        yield ": searching\n\n"
        parallel_start = time.time()
        print("[流式] 并行启动: RAG检索 + 情感分析...")

        sentiment = {"emotion": "neutral", "intensity": 0.5}  # 默认值
        try:
            with ThreadPoolExecutor(max_workers=2) as executor:
                retrieval_future = executor.submit(rag.query, question)
                sentiment_future = executor.submit(rag.analyze_sentiment, question, history)

                try:
                    results = retrieval_future.result(timeout=20)
                except TimeoutError:
                    yield f"data: {json.dumps({'error': '检索超时'}, ensure_ascii=False)}\n\n"
                    yield "data: [DONE]\n\n"
                    return

                try:
                    sentiment = sentiment_future.result(timeout=10)
                except TimeoutError:
                    logger.warning("情感分析超时，使用默认值 neutral")
        except Exception as e:
            logger.warning(f"并行执行异常: {e}，使用默认情感值")

        parallel_end = time.time()
        print(f"[流式] 并行阶段完成: {parallel_end - parallel_start:.1f}s "
              f"(文本情感: {sentiment.get('emotion', '?')}/{sentiment.get('intensity', '?')})")

        # ---- P3: 多模态情感融合（文本 + 语音） ----
        fused = dict(sentiment)  # 默认以文本情感为准
        if voice_emotion and voice_emotion.get('emotion') and not voice_emotion.get('error'):
            ve_emo = voice_emotion.get('emotion', 'neutral')
            ve_int = voice_emotion.get('intensity', 0.5)
            tx_emo = sentiment.get('emotion', 'neutral')
            tx_int = sentiment.get('intensity', 0.5)

            # 通过映射表判断语音与文本是否情感一致
            compatible = VOICE_TO_TEXT_EMOTION.get(ve_emo, ['neutral'])

            if tx_emo in compatible:
                # 语音与文本情感一致 → 增强置信度
                fused['intensity'] = round(min(tx_int * 0.7 + ve_int * 0.3 + 0.1, 1.0), 2)
            elif tx_emo == 'neutral' and ve_emo != 'neutral':
                # 文本中性但语音有情绪 → 语音信号主导，取映射表第一个代表性标签
                fused['emotion'] = compatible[0]
                fused['intensity'] = round(ve_int * 0.7, 2)
            else:
                # 文本与语音冲突 → 文本主导，降低强度
                fused['intensity'] = round(max(tx_int * 0.7 - 0.1, 0.3), 2)

            print(f"[融合] 文本={tx_emo}/{tx_int} + 语音={ve_emo}/{ve_int}"
                  f" → 融合={fused['emotion']}/{fused['intensity']}")
        elif voice_emotion and voice_emotion.get('error'):
            print(f"[融合] 语音特征提取失败: {voice_emotion['error']}，使用纯文本情感")

        # 推送情感到前端（驱动 Live2D 表情）
        yield f"data: {json.dumps({'type': 'emotion', 'emotion': fused.get('emotion', 'neutral'), 'intensity': fused.get('intensity', 0.5)}, ensure_ascii=False)}\n\n"

        # --- 第3步: LLM 流式生成（使用预检索结果 + 情感调整 prompt）---
        llm_start = time.time()
        first_token_time = None
        print("[流式] LLM 流式生成启动...")

        for token in rag.stream_answer(question, pre_results=results, sentiment=fused, history=history):
            if first_token_time is None:
                first_token_time = time.time()
                print(f"[流式] 首 token: {(first_token_time - llm_start) * 1000:.0f}ms")

            stripped = _strip_emoji(token)
            if stripped:
                full_text += stripped
                yield f"data: {json.dumps({'type': 'text', 'token': stripped}, ensure_ascii=False)}\n\n"

        llm_end = time.time()
        print(f"[流式] LLM 完成: {llm_end - llm_start:.1f}s")

        # --- 保存 ---
        if full_text:
            inter = Interaction.objects.create(
                session=session,
                input_type="text",
                input_content=question,
                output_text=full_text,
                emotion_label=fused.get("emotion", "neutral"),
                latency_ms=int((time.time() - total_start) * 1000),
            )
            if not _is_failure_response(full_text):
                cache_service.set(cache_key, full_text, timeout=3600)
            else:
                print(f"[缓存] 检测到失败响应，跳过缓存: {full_text[:80]}...")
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
                    emotion_label=fused.get("emotion", "neutral"),
                    latency_ms=int((time.time() - total_start) * 1000),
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
        # 校验会话归属：防止用户通过 session_id 访问他人会话记录
        try:
            session = Session.objects.get(id=session_id)
        except Session.DoesNotExist:
            return JsonResponse({'interactions': []})
        if session.user is not None:
            if user is None or not user.is_authenticated or session.user != user:
                return JsonResponse({'interactions': []})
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
