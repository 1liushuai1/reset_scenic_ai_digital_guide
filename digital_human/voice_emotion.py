"""
语音情感识别模块 (P3 - 多模态情感分析)
======================================
使用 emotion2vec 神经网络从语音中识别情感。

主路径: emotion2vec (FunASR AutoModel) → {happy:0.73, sad:0.05, ...}
降级路径: librosa 声学特征 + 规则映射（模型加载失败时自动切换）

输出: {'emotion': str, 'intensity': 0.0~1.0, 'features': dict, 'method': 'emotion2vec'|'librosa_rules'}
失败: {'emotion': 'neutral', 'intensity': 0.5, 'error': str}
"""

import threading
import numpy as np

# ---- emotion2vec → 文本侧 11 标签映射 ----
# emotion2vec 输出 anger/disgust/fear/happy/neutral/sad/surprise/other
# 文本侧 analyze_sentiment 输出 11 种细腻标签
EMOTION2VEC_TO_TEXT = {
    'angry':      'angry',
    'disgusted':  'angry',       # 厌恶 → 愤怒
    'fearful':    'worried',     # 恐惧 → 担忧
    'happy':      'happy',
    'neutral':    'neutral',
    'other':      'neutral',     # 无法归类 → 中性
    'sad':        'sad',
    'surprised':  'surprised',
}


# ---- emotion2vec 模型懒加载 ----
_EMOTION_MODEL = None
_EMOTION_LOCK = threading.Lock()


def _get_emotion2vec():
    """线程安全的懒加载 emotion2vec 模型"""
    global _EMOTION_MODEL
    if _EMOTION_MODEL is not None:
        return _EMOTION_MODEL

    with _EMOTION_LOCK:
        if _EMOTION_MODEL is not None:
            return _EMOTION_MODEL

        try:
            from funasr import AutoModel
            _EMOTION_MODEL = AutoModel(
                model="iic/emotion2vec_plus_large",
                disable_update=True,
            )
            print("[emotion2vec] 模型加载成功")
        except Exception as e:
            _EMOTION_MODEL = False  # 标记为不可用
            print(f"[emotion2vec] 模型加载失败，将降级到 librosa 规则: {e}")

        return _EMOTION_MODEL


def _emotion2vec_predict(wav_path: str) -> dict:
    """使用 emotion2vec 模型推理"""
    model = _get_emotion2vec()
    if model is False or model is None:
        raise RuntimeError("emotion2vec 模型不可用")

    result = model.generate(
        wav_path,
        granularity="utterance",
        extract_embedding=False,
    )
    if not result or len(result) == 0:
        raise ValueError("emotion2vec 返回空结果")

    labels = result[0].get("labels", [])
    scores = result[0].get("scores", [])

    if not labels or not scores:
        raise ValueError("emotion2vec 结果缺少 labels/scores")

    # 找最高分标签
    top_idx = int(np.argmax(scores))
    raw_emotion = labels[top_idx]
    raw_score = float(scores[top_idx])

    # 兼容中英双语标签（如 '开心/happy' → 'happy'）
    if '/' in raw_emotion:
        raw_emotion = raw_emotion.split('/')[-1]

    # 映射到文本侧标签体系
    mapped = EMOTION2VEC_TO_TEXT.get(raw_emotion, 'neutral')

    return {
        'emotion': mapped,
        'intensity': round(raw_score, 2),
        'features': {lab: round(sc, 3) for lab, sc in zip(labels, scores)},
        'method': 'emotion2vec',
    }


# ---- 降级路径：librosa 规则（保留旧实现） ----

_LIBROSA = None


def _get_librosa():
    """延迟导入，避免未安装时阻塞服务启动"""
    global _LIBROSA
    if _LIBROSA is None:
        try:
            import librosa
            _LIBROSA = librosa
        except ImportError:
            pass
    return _LIBROSA


def _rule_based_predict(wav_path: str) -> dict:
    """librosa 声学特征 + 规则映射（降级路径）"""
    import soundfile as sf

    librosa = _get_librosa()
    if librosa is None:
        return {'emotion': 'neutral', 'intensity': 0.5,
                'error': 'librosa 未安装', 'method': 'librosa_rules'}

    y, sr = sf.read(wav_path, dtype='float32')
    if sr != 16000:
        y = librosa.resample(y=y, orig_sr=sr, target_sr=16000)
        sr = 16000

    if len(y) < sr * 0.3:
        return {'emotion': 'neutral', 'intensity': 0.5,
                'error': '音频过短', 'method': 'librosa_rules'}

    rms = float(np.sqrt(np.mean(y ** 2)))
    rms_db = float(20 * np.log10(rms + 1e-10))

    f0, voiced_flag, _ = librosa.pyin(y, fmin=80, fmax=400, sr=sr, fill_na=0)
    f0_voiced = f0[voiced_flag] if np.any(voiced_flag) else np.array([0])
    f0_mean = float(np.mean(f0_voiced))
    f0_std = float(np.std(f0_voiced))

    zcr = float(np.mean(librosa.feature.zero_crossing_rate(
        y=y, frame_length=512, hop_length=256)))

    centroid = float(np.mean(
        librosa.feature.spectral_centroid(y=y, sr=sr)))

    features = {
        'rms_db': round(rms_db, 1),
        'f0_mean': round(f0_mean, 1),
        'f0_std': round(f0_std, 1),
        'zcr': round(zcr, 4),
        'centroid': round(centroid, 1),
    }

    high_energy = rms_db > -25
    high_variation = f0_std > 20
    fast_speech = zcr > 0.08
    bright_tone = centroid > 1500

    # 注意：降级路径输出与 views.py VOICE_TO_TEXT_EMOTION 兼容的三标签
    if not high_energy and not fast_speech and f0_mean < 150:
        emotion = 'negative'
        intensity = round(0.4 + min(f0_std / 80, 0.5), 2)
    elif high_energy and fast_speech and high_variation:
        emotion = 'positive'
        intensity = round(0.5 + min(rms_db / 40, 0.5), 2)
    elif high_energy and not bright_tone:
        emotion = 'negative'
        intensity = round(0.5 + min(rms_db / 35, 0.5), 2)
    elif bright_tone and high_variation:
        emotion = 'positive'
        intensity = round(0.4 + min(f0_std / 60, 0.5), 2)
    else:
        emotion = 'neutral'
        intensity = 0.5

    return {
        'emotion': emotion,
        'intensity': min(intensity, 1.0),
        'features': features,
        'method': 'librosa_rules',
    }


# ---- 主入口 ----

def extract_voice_emotion(wav_path: str) -> dict:
    """
    从 16kHz 单声道 WAV 提取语音情感。

    优先使用 emotion2vec 神经网络，失败时自动降级到 librosa 规则。

    返回: {
        'emotion': str,       # 情感标签（与文本侧 11 标签体系对齐）
        'intensity': float,   # 置信度 0.0~1.0
        'features': dict,     # 声学特征或概率分布
        'method': str,        # 'emotion2vec' | 'librosa_rules'
    }
    失败: {'emotion': 'neutral', 'intensity': 0.5, 'error': str}
    """
    # 主路径：emotion2vec 模型推理
    try:
        return _emotion2vec_predict(wav_path)
    except Exception as e:
        print(f"[voice_emotion] emotion2vec 失败，降级到 librosa: {e}")

    # 降级路径：librosa 规则
    try:
        return _rule_based_predict(wav_path)
    except Exception as e:
        return {'emotion': 'neutral', 'intensity': 0.5,
                'error': str(e), 'method': 'none'}
