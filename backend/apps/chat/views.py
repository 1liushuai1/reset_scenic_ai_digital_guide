import json
import time
import sys
import threading
from pathlib import Path
from typing import Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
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
    获取活跃会话，自动处理超时。
    - 会话存在且活跃 + 30分钟内 → 返回 session
    - 会话存在且活跃 + 超过30分钟 → 自动结束，返回 None
    - 会话不存在或已结束 → 返回 None
    """
    from datetime import timedelta
    try:
        session = Session.objects.get(id=session_id)
    except Session.DoesNotExist:
        return None

    if session.status != 'active':
        return None

    timeout = session.last_active + timedelta(minutes=SESSION_TIMEOUT_MINUTES)
    if timezone.now() > timeout:
        session.end_session()
        return None

    return session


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

        # 结束该用户之前的活跃会话（一个用户同时只有一个活跃会话）
        if user:
            Session.objects.filter(user=user, status='active').update(
                status='ended',
                end_time=timezone.now()
            )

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
        session = _get_active_session(session_id)
        if not session:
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
# 句级分割
# ═══════════════════════════════════════════════════════════════

def _smart_sentence_split(
    text_buffer: str, is_first: bool = False
) -> Tuple[Optional[str], str, bool]:
    """
    从文本缓冲区中检测完整句子（只在句号/问号/感叹号处分割，不在逗号处截断）。
    返回: (完整句子 or None, 剩余缓冲区, 是否应该朗读)
    """
    best_pos = -1
    best_len = 0
    for pat in ("。", "！", "？", ".\n", "!\n", "?\n"):
        pos = text_buffer.rfind(pat)
        if pos > best_pos:
            best_pos = pos
            best_len = len(pat)

    if best_pos == -1:
        return None, text_buffer, False

    sentence = text_buffer[:best_pos + 1]
    remaining = text_buffer[best_pos + best_len:]
    return sentence, remaining, True


# ═══════════════════════════════════════════════════════════════
# Flask TTS 调用（后台线程 → 本地 Edge-TTS）
# ═══════════════════════════════════════════════════════════════

FLASK_TTS_URL = "http://127.0.0.1:5000/api/tts"


def _call_flask_tts(text: str) -> Optional[str]:
    """调用 Flask Edge-TTS 端点，返回 audio_url 或 None"""
    try:
        resp = http_requests.post(FLASK_TTS_URL,
            json={"text": text}, timeout=30)
        data = resp.json()
        if data.get("success"):
            return data["audio_url"]
    except Exception as e:
        print(f"[TTS] Flask 调用失败: {e}")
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
    session = _get_active_session(session_id)
    if not session:
        return JsonResponse({"error": "会话不存在、已过期或已结束"}, status=404)

    cache_key = cache_service.make_key_md5("qa", question.strip())

    def generate():
        nonlocal question, session, total_start
        full_text = ""

        try:
            # --- 第1步: Redis 缓存 ---
            cached_answer = cache_service.get(cache_key)
            if cached_answer:
                print(f"[流式] 缓存命中: '{cached_answer[:30]}...'")
                for char in cached_answer:
                    full_text += char
                    yield f"data: {json.dumps({'type': 'text', 'token': char}, ensure_ascii=False)}\n\n"
                yield "data: [DONE]\n\n"
                return

            # --- 第2步: LLM 流式生成 ---
            yield ": searching\n\n"
            llm_start = time.time()
            first_token_time = None
            print("[流式] LLM 流式生成启动...")

            for token in rag_stream_answer(question):
                if first_token_time is None:
                    first_token_time = time.time()
                    print(f"[流式] 首 token: {(first_token_time - llm_start) * 1000:.0f}ms")

                full_text += token
                yield f"data: {json.dumps({'type': 'text', 'token': token}, ensure_ascii=False)}\n\n"

            llm_end = time.time()
            print(f"[流式] LLM 完成: {llm_end - llm_start:.1f}s")

            yield "data: [DONE]\n\n"

            # --- 保存 ---
            if full_text:
                Interaction.objects.create(
                    session=session,
                    input_type="text",
                    input_content=question,
                    output_text=full_text,
                    emotion_label=label_emotion(question),
                )
                cache_service.set(cache_key, full_text, timeout=3600)
                session.last_active = timezone.now()
                session.save(update_fields=["last_active"])

            total_end = time.time()
            print(f"[流式] 全链路: {total_end - total_start:.1f}s")

        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"[流式] 异常: {e}")
            yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingHttpResponse(generate(), content_type="text/event-stream")


def rag_stream_answer(question: str):
    """RAG 流式回答的便捷包装"""
    if rag_service is None:
        yield "RAG 服务暂不可用。"
        return
    try:
        rag = rag_service.get_rag_service()
        yield from rag.stream_answer(question)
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

    qs = Interaction.objects.all()
    if user:
        qs = qs.filter(session__user=user)
    else:
        # 游客按 session_id 过滤（兼容旧版）
        session_id = request.GET.get('session_id', '')
        if session_id:
            qs = qs.filter(session_id=session_id)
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
            'created_at': item.created_at.isoformat() if item.created_at else None,
        })

    return JsonResponse({'interactions': history})
