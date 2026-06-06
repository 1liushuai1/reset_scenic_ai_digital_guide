#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TTS 提供者抽象层 — 支持 Edge-TTS / Qwen3-TTS 可切换
"""

import os
import time
import hashlib
import asyncio
import traceback
from abc import ABC, abstractmethod


class BaseTTSSynthesizer(ABC):
    """TTS 合成器基类"""

    def __init__(self, audio_dir: str, cache_days: int = 3):
        self.audio_dir = audio_dir
        self.cache_days = cache_days

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """提供者标识，如 'edge_tts' / 'qwen_tts'"""
        ...

    @abstractmethod
    def valid_voices(self) -> dict:
        """返回 {voice_id: display_name} 映射"""
        ...

    @abstractmethod
    def default_voice(self) -> str:
        """默认音色 ID"""
        ...

    def get_cache_path(self, text: str, voice_id: str) -> tuple:
        """返回 (filename, filepath)，根据文本+提供者+音色做 MD5 缓存"""
        key = f"{self.provider_name}_{text}_{voice_id}"
        filename = f"{hashlib.md5(key.encode()).hexdigest()}.mp3"
        filepath = os.path.join(self.audio_dir, filename)
        return filename, filepath

    @abstractmethod
    def synthesize(self, text: str, voice_id: str, output_path: str):
        """
        合成语音并写入 output_path（.mp3）。
        需由子类实现。异常由调用方处理。
        """
        ...


# ═══════════════════════════════════════════════
# Edge-TTS 实现（原有逻辑抽离）
# ═══════════════════════════════════════════════

class EdgeTTSSynthesizer(BaseTTSSynthesizer):
    """Microsoft Edge-TTS（免费）"""

    VALID_VOICES = {
        "zh-CN-XiaoxiaoNeural": "晓晓 - 标准女声",
        "zh-CN-XiaoyiNeural":   "晓伊 - 活泼女声",
        "zh-CN-XiaochenNeural": "晓辰 - 温柔女声",
        "zh-CN-XiaohanNeural":  "晓涵 - 甜美女声",
        "zh-CN-YunxiNeural":    "云希 - 年轻男声",
        "zh-CN-YunjianNeural":  "云健 - 新闻男声",
        "zh-CN-YunyangNeural":  "云扬 - 深沉男声",
    }

    DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"

    @property
    def provider_name(self) -> str:
        return "edge_tts"

    def valid_voices(self) -> dict:
        return self.VALID_VOICES

    def default_voice(self) -> str:
        return self.DEFAULT_VOICE

    def synthesize(self, text: str, voice_id: str, output_path: str):
        import edge_tts

        async def _gen():
            communicate = edge_tts.Communicate(text, voice_id)
            await communicate.save(output_path)

        # 使用持久事件循环（从 app.py 导入）
        from app import run_async
        run_async(_gen())


# ═══════════════════════════════════════════════
# Qwen3-TTS（阿里云百炼 DashScope）
# ═══════════════════════════════════════════════

class QwenTTSSynthesizer(BaseTTSSynthesizer):
    """阿里云百炼 Qwen3-TTS（付费，音质更好）"""

    VALID_VOICES = {
        "Cherry":  "Cherry - 通用女声",
        "Stella":  "Stella - 通用女声",
        "Lucas":   "Lucas - 通用男声",
        "William": "William - 通用男声",
        "Eva":     "Eva - 通用女声",
        "Ethan":   "Ethan - 通用男声",
        "Grace":   "Grace - 通用女声",
        "Henry":   "Henry - 通用男声",
        "Isabella": "Isabella - 通用女声",
        "Jack":    "Jack - 通用男声",
        "Kevin":   "Kevin - 通用男声",
        "Lily":    "Lily - 通用女声",
        "Mia":     "Mia - 通用女声",
        "Noah":    "Noah - 通用男声",
        "Olivia":  "Olivia - 通用女声",
        "Penny":   "Penny - 通用女声",
        "Quinn":   "Quinn - 通用女声",
        "Rose":    "Rose - 通用女声",
        "Sophia":  "Sophia - 通用女声",
        "Tony":    "Tony - 通用男声",
        "Una":     "Una - 通用女声",
        "Vivian":  "Vivian - 通用女声",
        "Wendy":   "Wendy - 通用女声",
        "Xavier":  "Xavier - 通用男声",
        "Yoyo":    "Yoyo - 通用女声",
        "Zoe":     "Zoe - 通用女声",
    }

    DEFAULT_VOICE = "Cherry"

    def __init__(self, audio_dir: str, api_key: str, cache_days: int = 3):
        super().__init__(audio_dir, cache_days)
        self.api_key = api_key
        self.api_base = "https://dashscope.aliyuncs.com/api/v1"

    @property
    def provider_name(self) -> str:
        return "qwen_tts"

    def valid_voices(self) -> dict:
        return self.VALID_VOICES

    def default_voice(self) -> str:
        return self.DEFAULT_VOICE

    def synthesize(self, text: str, voice_id: str, output_path: str):
        """
        调用 DashScope Qwen3-TTS 合成语音。
        使用 dashscope SDK → 下载音频 URL → 写入 output_path。
        """
        import dashscope
        from dashscope import MultiModalConversation
        import requests as _requests

        response = MultiModalConversation.call(
            model="qwen3-tts-flash",
            text=text,
            voice=voice_id,
            language_type="Chinese",
            stream=False,
            api_key=self.api_key,
        )

        if response.status_code != 200:
            raise RuntimeError(
                f"Qwen TTS 失败 (code={response.status_code}): {response.message}"
            )

        try:
            audio_url = response.output.audio.url
        except (AttributeError, KeyError):
            raise RuntimeError(f"Qwen TTS 返回格式异常，无法提取音频 URL")

        audio_resp = _requests.get(audio_url, timeout=30)
        audio_resp.raise_for_status()
        with open(output_path, "wb") as f:
            f.write(audio_resp.content)


# ═══════════════════════════════════════════════
# 工厂函数
# ═══════════════════════════════════════════════

def create_tts_synthesizer(provider: str, audio_dir: str,
                           api_key: str = None) -> BaseTTSSynthesizer:
    """
    根据 provider 标识创建 TTS 合成器实例。

    provider: 'edge_tts' | 'qwen_tts'
    如果 qwen_tts 但 api_key 为空，自动回退到 edge_tts。
    """
    if provider == "qwen_tts":
        if api_key:
            return QwenTTSSynthesizer(audio_dir=audio_dir, api_key=api_key)
        else:
            print("[TTS] Qwen-TTS 无 API Key，回退到 Edge-TTS")
            return EdgeTTSSynthesizer(audio_dir=audio_dir)

    # 默认：Edge-TTS
    return EdgeTTSSynthesizer(audio_dir=audio_dir)
