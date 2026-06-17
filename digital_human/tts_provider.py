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
    def synthesize(self, text: str, voice_id: str, output_path: str, emotion: str = None):
        """
        合成语音并写入 output_path（.mp3）。
        emotion: 可选情绪标签，Edge-TTS 通过 SSML 实现语气变化。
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

    def synthesize(self, text: str, voice_id: str, output_path: str, emotion: str = None):
        import edge_tts

        async def _gen():
            communicate = edge_tts.Communicate(text, voice_id)
            await communicate.save(output_path)

        from app import run_async
        run_async(_gen())


# ═══════════════════════════════════════════════
# Qwen3-TTS（阿里云百炼 DashScope）
# ═══════════════════════════════════════════════

class QwenTTSSynthesizer(BaseTTSSynthesizer):
    """阿里云百炼 Qwen3-TTS（付费，音质更好）"""

    # Qwen3-TTS 真实音色（49个），来源: https://qwen.ai/blog?id=qwen3-tts-1128
    VALID_VOICES = {
        # 女声
        "Cherry":    "芊悦 - 阳光积极女声",
        "Serena":    "苏瑶 - 温柔女声",
        "Chelsie":   "千雪 - 清冷女声",
        "Vivian":    "十三 - 知性女声",
        "Maia":      "四月 - 柔和女声",
        "Bella":     "萌宝 - 童声女声",
        "Jennifer":  "詹妮弗 - 职业女声",
        "Katerina":  "卡捷琳娜 - 俄式女声",
        "Mia":       "乖小妹 - 乖巧女声",
        "Bellona":   "燕铮莺 - 英气女声",
        "Bunny":     "萌小姬 - 可爱女声",
        "Nini":      "邻家妹妹 - 邻家女声",
        "Seren":     "小婉 - 温婉女声",
        "Stella":    "少女阿月 - 元气少女",
        "Sonrisa":   "索尼莎 - 西语女声",
        "Dolce":     "多尔切 - 意式女声",
        "Ono Anna":  "小野杏 - 日系女声",
        "Momo":      "茉兔 - 甜美女声",
        "Moon":      "月白 - 清淡女声",
        "Mochi":     "沙小弥 - 童趣女声",
        "Ebona":     "诡婆婆 - 沙哑女声",
        "Pip":       "顽屁小孩 - 顽皮童声",
        "Sohee":     "素熙 - 韩式女声",
        # 男声
        "Ethan":     "晨煦 - 阳光男声",
        "Kai":       "凯 - 沉稳男声",
        "Ryan":      "甜茶 - 温柔男声",
        "Aiden":     "艾登 - 磁性男声",
        "Eldric Sage": "沧明子 - 道士男声",
        "Vincent":   "田叔 - 中年男声",
        "Neil":      "阿闻 - 青年男声",
        "Arthur":    "徐大爷 - 老年男声",
        "Elias":     "墨讲师 - 讲师男声",
        "Nofish":    "不吃鱼 - 搞怪男声",
        "Emilien":   "埃米尔安 - 法式男声",
        "Radio Gol": "拉迪奥·戈尔 - 播音男声",
        "Alek":      "阿列克 - 俄式男声",
        "Lenn":      "莱恩 - 英式男声",
        "Andre":     "安德雷 - 葡式男声",
        "Bodega":    "博德加 - 西式男声",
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

    # 用户情绪 → AI回复语气（Qwen-TTS instruct 自然语言指令）
    # 核心原则：语音语气应体现AI对用户情绪的"回应"，而非复刻用户情绪
    # 例如：用户angry → AI用抱歉/共情的语气，而非严肃克制的语气
    EMOTION_INSTRUCTIONS = {
        "happy":       "用开心活泼的语气说话，听起来很高兴",
        "excited":     "用兴奋热情的语气说话，充满活力",
        "satisfied":   "用温柔满足的语气说话，带着笑意",
        "sad":         "用温柔抚慰的语气说话，带着关切与理解",
        "disappointed": "用诚恳体谅的语气说话，带着理解与歉意",
        "angry":       "用抱歉、温和的语气说话，带着真诚的理解与共情",
        "worried":     "用轻柔安抚的语气说话，让人感到安心与信赖",
        "fearful":     "用温和镇定的语气说话，给人安全感与信心",
        "surprised":   "用轻快好奇的语气说话，带着新鲜感与热情",
        "confused":    "用耐心温和的语气说话，娓娓道来",
        "curious":     "用轻快探询的语气说话，像在分享有趣的秘密",
        "neutral":     "用温暖亲切的语气说话，像一名热情专业的导游",
    }

    def synthesize(self, text: str, voice_id: str, output_path: str, emotion: str = None):
        """
        调用 DashScope Qwen3-TTS 合成语音（支持情感指令）。
        """
        import requests as _requests

        # 有情绪时用 instruct 模型 + 自然语言指令
        instruction = self.EMOTION_INSTRUCTIONS.get(emotion) if emotion else None
        if instruction:
            model = "qwen3-tts-instruct-flash"
        else:
            model = "qwen3-tts-flash"

        body = {
            "model": model,
            "input": {
                "text": text,
                "voice": voice_id,
                "language_type": "Chinese",
            },
        }
        if instruction:
            body["input"]["instructions"] = instruction

        resp = _requests.post(
            "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json=body,
            timeout=60,
        )
        resp.raise_for_status()
        result = resp.json()

        if result.get("code") and result["code"] != "":
            raise RuntimeError(
                f"Qwen TTS 失败 (code={result.get('code')}): {result.get('message', '?')}"
            )

        try:
            audio_url = result["output"]["audio"]["url"]
        except (KeyError, TypeError):
            raise RuntimeError(f"Qwen TTS 返回格式异常: {result}")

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
