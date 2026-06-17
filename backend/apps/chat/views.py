import json
import logging
import re
import time
import sys
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from pathlib import Path
from django.db import transaction

import base64

logger = logging.getLogger(__name__)

from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from .models import Session, Interaction, TextFeedback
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


# ═══════════════════════════════════════════════════════════════
# 拍照识景 — Qwen-VL 视觉识别 + RAG 增强讲解
# ═══════════════════════════════════════════════════════════════

_VISION_PROMPT = """你是一个景区导览助手。请仔细观察这张图片，完成以下任务：
1. 判断图片中是否包含灵山胜境景区的景点、建筑、雕塑或自然景观
2. 如果识别到具体景点，请给出景点名称，并用一句话描述你看到的画面
3. 如果图片是人物自拍、食物、票据等非景点内容，也请如实说明
请直接回答，格式：
景点：【景点名称或"未识别到景点"】
描述：【一句话画面描述】

以下是灵山胜境各景点视觉特征参考，请优先根据这些特征进行匹配识别：

【灵山大照壁】39.8m长7m高巨大青石照壁，正面有鎏金"灵山胜境"四个大字，背靠太湖。
【五明桥】5座并列的汉白玉石拱桥，横跨水面，桥栏雕有莲花和飞天图案。
【佛足坛】一对巨型青铜佛足印，每只长1.2m，足心刻满吉祥花纹，游客常触摸。
【五智门】高16.8m宽35m的五门六柱汉白玉大牌坊，门楣有飞天、神兽雕刻。
【菩提大道】长约250m的林荫大道，两侧近百棵菩提树形成绿色拱廊。
【九龙灌浴】高27.2m的大型动态青铜雕塑群，中央鎏金太子佛高7.2m，周围九条飞龙环绕，圆形水池，莲花绽放时九龙喷水。
【降魔浮雕】长26m高4.6m的大型花岗岩石雕长卷，中央佛陀端坐，两侧魔鬼形象。
【阿育王柱】高16.9m的整块花岗岩大石柱，柱头有四头朝向四方的石狮。
【百子戏弥勒】高3m宽7.8m的青铜群雕，卧姿笑面弥勒佛袒胸露腹，身上爬满上百个嬉戏小孩。
【祥符禅寺】红墙黛瓦仿唐风格古寺，钟楼悬挂大铜钟，寺内有一棵千年古银杏树，秋季金黄。
【灵山大佛】88m高巨型青铜站立佛像，右手施无畏印举于胸前左手与愿印下垂，脚下有216级登云道台阶，可俯瞰太湖。
【佛教文化博览馆】位于大佛座基内，三层展馆，三层万佛殿满墙排列密集的小金佛。
【灵山梵宫】巨型宏伟建筑，米黄色石材外立面，顶部五座金色莲花塔错落分布，内部金碧辉煌有星空穹顶和巨幅琉璃壁画。
【五印坛城】藏式风格碉楼建筑群，白墙红边金顶，鎏金铜瓦，四面环水在湖心岛上，像微型布达拉宫。
【曼飞龙塔】白色塔群，一座高约17m主塔围绕八座小塔，金色塔刹，傣族南传佛教风格。
【无尽意斋】青砖灰瓦北京四合院建筑，隐藏在树林中，赵朴初纪念馆。
【佛手广场】高11.7m的巨大铜质佛手雕塑，五指朝天，游客排队摸佛手祈福。
【拈花广场】青石板大广场，中央12m高鎏金"拈花微笑"佛陀雕塑。
【梵天花海】大面积花田，格桑花、波斯菊等花海，有木质步道和凉亭。
【香月花街】长约800m禅意商业街，白墙黛瓦飞檐翘角，两侧挂中式灯笼。
【五灯湖】开阔湖面，木质栈道连接湖心六角亭，夜间有灯光投影秀。
【拈花堂】白墙黛瓦朱红门窗的中式禅堂，隐藏在竹林中。

注意：如果图片是自然景色（湖面、花海、山林等），请结合上述特征判断是否属于灵山胜境或拈花湾区域。"""


def _call_qwen_vl(image_base64: str) -> str:
    """
    调用 DashScope Qwen-VL 模型进行图像识别（OpenAI 兼容 API）。
    返回模型输出的文本描述。
    """
    import requests as _requests
    from django.conf import settings

    api_key = settings.DASHSCOPE_API_KEY
    if not api_key:
        raise RuntimeError("DASHSCOPE_API_KEY 未配置，无法使用视觉识别")

    # 确保 base64 有正确的 data URI 前缀
    if not image_base64.startswith("data:"):
        image_base64 = f"data:image/jpeg;base64,{image_base64}"

    body = {
        "model": "qwen-vl-plus",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": image_base64}},
                    {"type": "text", "text": _VISION_PROMPT},
                ],
            }
        ],
    }

    resp = _requests.post(
        "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=body,
        timeout=30,
    )
    resp.raise_for_status()
    result = resp.json()

    try:
        content = result["choices"][0]["message"]["content"]
        # 可能返回 list[dict] 或 str
        if isinstance(content, list):
            content = "".join(
                item.get("text", "") for item in content if isinstance(item, dict)
            )
        return content.strip()
    except (KeyError, IndexError) as e:
        raise RuntimeError(f"解析 Qwen-VL 响应失败: {e}\n原始响应: {result}")


@csrf_exempt
def vision_chat(request):
    """
    拍照识景 SSE 端点。
    流程：图片 → Qwen-VL 识别景点 → RAG 检索 → 流式生成讲解

    POST JSON: {"image": "<base64>", "session_id": "...", "question": "（可选）用户自定义问题"}
    Response: text/event-stream
    """
    import requests as _requests

    total_start = time.time()

    try:
        raw_body = request.body.decode("utf-8")
        data = json.loads(raw_body)
        image_b64 = data.get("image", "").strip()
        session_id = data.get("session_id", "")
        user_question = data.get("question", "").strip()
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "无效的 JSON"}, status=400)

    if not image_b64:
        return JsonResponse({"error": "缺少 image 参数"}, status=400)
    if not session_id:
        return JsonResponse({"error": "缺少 session_id"}, status=400)

    # 验证会话
    user = request.user if request.user.is_authenticated else None
    session, err = _get_active_session(session_id, user)
    if err == 'forbidden':
        return JsonResponse({"error": "无权访问此会话"}, status=403)
    if not session:
        return JsonResponse({"error": "会话不存在"}, status=404)

    return StreamingHttpResponse(
        _vision_stream_generator(session.id, image_b64, total_start, user_question),
        content_type="text/event-stream",
    )


def _vision_stream_generator(session_id: str, image_b64: str, total_start: float, user_question: str = ""):
    """
    Qwen-VL 识别 → RAG 增强 → SSE 流式输出的生成器
    user_question: 用户自定义问题（可选），优先级高于 Qwen-VL 自动生成
    """
    full_text = ""
    question = ""  # 用于保存到 Interaction

    # 查询 session
    try:
        session = Session.objects.get(id=session_id)
    except Session.DoesNotExist:
        yield f"data: {json.dumps({'error': '会话不存在'}, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"
        return

    session.last_active = timezone.now()
    session.save(update_fields=["last_active"])

    try:
        # --- 第1步: 调用 Qwen-VL 识别图片 ---
        yield ": analyzing image\n\n"
        yield f"data: {json.dumps({'type': 'status', 'message': '正在识别图片...'}, ensure_ascii=False)}\n\n"

        t0 = time.time()
        vision_result = _call_qwen_vl(image_b64)
        t1 = time.time()
        print(f"[视觉] Qwen-VL 识别完成 ({(t1 - t0) * 1000:.0f}ms): {vision_result[:120]}")

        # 解析识别结果
        spot_name = "未识别到景点"
        description = vision_result
        for line in vision_result.split("\n"):
            line = line.strip()
            if line.startswith("景点：") or line.startswith("景点:"):
                spot_name = line.split("：", 1)[-1].split(":", 1)[-1].strip()
            elif line.startswith("描述：") or line.startswith("描述:"):
                description = line.split("：", 1)[-1].split(":", 1)[-1].strip()

        # 清理 spot_name（去除可能的【】等符号）
        spot_name_clean = spot_name.strip("【】[] \t")
        # 再去掉引号
        spot_name_clean = spot_name_clean.strip("\"'“”'")

        # 推送识别结果给前端
        yield f"data: {json.dumps({'type': 'vision', 'spot': spot_name_clean, 'description': description}, ensure_ascii=False)}\n\n"

        # --- 第2步: RAG 检索 + 流式生成 ---
        if rag_service is None:
            yield f"data: {json.dumps({'error': 'RAG 服务暂不可用'}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
            return

        rag = rag_service.get_rag_service()
        yield ": searching\n\n"

        # RAG 检索：优先用景点名精准检索，提高召回率
        if spot_name_clean != "未识别到景点":
            rag_query = f"{spot_name_clean} 景点介绍 建筑特色 文化背景"
        else:
            rag_query = description[:200]
        results = rag.query(rag_query)

        # 构造对话问题：始终融入已识别的景点名
        if user_question:
            if spot_name_clean != "未识别到景点":
                question = f"关于{spot_name_clean}，用户问：{user_question}"
            else:
                question = user_question
        elif spot_name_clean == "未识别到景点":
            question = f"用户上传了一张图片，图片内容描述：{description}。请以导游身份友好回复，可以引导用户描述想了解的景点。"
        else:
            # 不用"详细介绍"避免触发 DETAIL 模式（要求6-10句）与 max_tokens 冲突
            question = f"请给用户介绍一下{spot_name_clean}。用户上传的图片显示：{description}"

        # 流式生成（图片识别场景 300 token ≈ 200-250 字，确保景点介绍完整）
        print(f"[视觉] RAG 流式生成启动, rag_query={rag_query[:60]}..., question={question[:80]}...")
        for token in rag.stream_answer(question, pre_results=results, max_tokens=300):
            stripped = _strip_emoji(token)
            if stripped:
                full_text += stripped
                yield f"data: {json.dumps({'type': 'text', 'token': stripped}, ensure_ascii=False)}\n\n"

        # --- 保存 Interaction ---
        if full_text:
            inter = Interaction.objects.create(
                session=session,
                input_type="vision",
                input_content=f"[图片] {question[:500]}",
                output_text=full_text,
                emotion_label="neutral",
                latency_ms=int((time.time() - total_start) * 1000),
            )
            cache_key = cache_service.make_key_md5("qa", question.strip())
            if not _is_failure_response(full_text):
                cache_service.set(cache_key, full_text, timeout=3600)
            yield f"data: {json.dumps({'type': 'meta', 'interaction_id': inter.id}, ensure_ascii=False)}\n\n"

        yield "data: [DONE]\n\n"

        session.last_active = timezone.now()
        session.save(update_fields=["last_active"])

        total_end = time.time()
        print(f"[视觉] 全链路完成: {total_end - total_start:.1f}s")

    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"[视觉] 异常: {e}")
        yield f"data: {json.dumps({'error': f'视觉识别失败: {str(e)}'}, ensure_ascii=False)}\n\n"
        if full_text:
            try:
                Interaction.objects.create(
                    session=session,
                    input_type="vision",
                    input_content=f"[图片] {question[:500]}" if question else "[图片]",
                    output_text=full_text,
                    emotion_label="neutral",
                    latency_ms=int((time.time() - total_start) * 1000),
                )
                session.last_active = timezone.now()
                session.save(update_fields=["last_active"])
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


def text_feedback(request):
    """
    文字反馈：提交 + 查看历史
    POST /api/chat/text-feedback/  → 提交文字反馈
    GET  /api/chat/text-feedback/  → 获取当前用户的反馈列表
    """
    user = request.user if request.user.is_authenticated else None

    if request.method == 'POST':
        try:
            body = json.loads(request.body.decode('utf-8'))
        except json.JSONDecodeError:
            return JsonResponse({'error': '请求体格式错误'}, status=400)

        content = (body.get('content') or '').strip()
        if not content:
            return JsonResponse({'error': '反馈内容不能为空'}, status=400)
        if len(content) > 1000:
            return JsonResponse({'error': '反馈内容不能超过1000字'}, status=400)

        try:
            fb = TextFeedback.objects.create(user=user, content=content)
            return JsonResponse({
                'success': True,
                'item': {
                    'id': fb.id,
                    'content': fb.content,
                    'created_at': fb.created_at.isoformat(),
                }
            })
        except Exception as e:
            logger.error(f'提交文字反馈失败: {e}')
            return JsonResponse({'error': '提交失败，请稍后再试'}, status=500)

    if request.method == 'GET':
        try:
            qs = TextFeedback.objects.all()
            if user:
                qs = qs.filter(user=user)
            else:
                qs = qs.filter(user__isnull=True)
            qs = qs.order_by('-created_at')[:50]

            items = []
            for item in qs:
                items.append({
                    'id': item.id,
                    'content': item.content,
                    'created_at': item.created_at.isoformat() if item.created_at else None,
                })

            return JsonResponse({
                'items': items,
                'stats': {'total': len(items)},
            })
        except Exception as e:
            logger.error(f'获取文字反馈列表失败: {e}')
            return JsonResponse({'error': str(e)}, status=500)

    return JsonResponse({'error': '仅支持 GET/POST 请求'}, status=405)
