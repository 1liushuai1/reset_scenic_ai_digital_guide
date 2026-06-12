#!/usr/bin/env python3
"""批量生成所有音色的问候语 + 3句固定对话音频"""
import os, sys, asyncio, requests, time

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(__file__))

from dotenv import load_dotenv
load_dotenv(os.path.join("..", ".env"), override=True)

API_KEY = os.environ.get("DASHSCOPE_API_KEY", "")
OUTPUT_DIR = os.path.join("static", "preview")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# 自动问候语（进页面自动播放）
AUTO_GREETING = "您好！我是您的导游，有什么可以帮助您的吗？"

# 3句点击固定对话
CLICK_DIALOGUES = [
    "有什么可以帮助您的吗",
    "欢迎来到灵山，遇到什么问题，您尽管说",
    "您好，请问有什么需要帮助的吗",
]

# ═══════════════════════════════════════════════
# Edge-TTS 音色
# ═══════════════════════════════════════════════
EDGE_VOICES = [
    "zh-CN-XiaoxiaoNeural",
    "zh-CN-XiaoyiNeural",
    "zh-CN-YunxiNeural",
    "zh-CN-YunjianNeural",
    "zh-CN-YunyangNeural",
]

# ═══════════════════════════════════════════════
# Qwen-TTS 音色（精简后的9个）
# ═══════════════════════════════════════════════
QWEN_VOICES = [
    "Cherry", "Serena", "Maia", "Mia", "Bellona", "Jennifer",
    "Ethan", "Kai", "Aiden",
]


async def generate_edge(text: str, voice: str, filepath: str, retries: int = 3):
    """Edge-TTS 合成（含重试）"""
    import edge_tts
    for attempt in range(retries):
        try:
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save(filepath)
            return
        except Exception as e:
            if attempt < retries - 1:
                wait = (attempt + 1) * 2
                print(f"  [重试] {voice} 第{attempt+1}次失败，{wait}s后重试...")
                await asyncio.sleep(wait)
            else:
                raise


def generate_qwen(text: str, voice: str, filepath: str):
    """Qwen-TTS 合成"""
    body = {
        "model": "qwen3-tts-flash",
        "input": {
            "text": text,
            "voice": voice,
            "language_type": "Chinese",
        },
    }
    resp = requests.post(
        "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation",
        headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
        json=body,
        timeout=60,
    )
    resp.raise_for_status()
    result = resp.json()
    if result.get("code") and result["code"] != "":
        raise RuntimeError(f"Qwen TTS 失败: {result.get('message', '?')}")
    audio_url = result["output"]["audio"]["url"]
    audio_data = requests.get(audio_url, timeout=30).content
    with open(filepath, "wb") as f:
        f.write(audio_data)


def main():
    total = 0

    # ── Edge-TTS ──
    for voice in EDGE_VOICES:
        # 自动问候
        fname = f"greeting_edge_{voice}.mp3"
        fpath = os.path.join(OUTPUT_DIR, fname)
        if not os.path.exists(fpath):
            print(f"[Edge] 生成自动问候: {voice}")
            try:
                asyncio.run(generate_edge(AUTO_GREETING, voice, fpath))
                total += 1
            except Exception as e:
                print(f"[Edge] ✗ 问候失败 {voice}: {e}")
            time.sleep(0.5)
        else:
            print(f"[Edge] 跳过(已存在): {fname}")

        # 3句点击对话
        for i, text in enumerate(CLICK_DIALOGUES, 1):
            fname = f"click_{voice}_{i}.mp3"
            fpath = os.path.join(OUTPUT_DIR, fname)
            if not os.path.exists(fpath):
                print(f"[Edge] 生成点击对话{i}: {voice}")
                try:
                    asyncio.run(generate_edge(text, voice, fpath))
                    total += 1
                except Exception as e:
                    print(f"[Edge] ✗ 点击对话{i}失败 {voice}: {e}")
                time.sleep(0.5)
            else:
                print(f"[Edge] 跳过(已存在): {fname}")

    if not API_KEY:
        print("[Qwen] 无 API Key，跳过 Qwen-TTS")
        print(f"\nDone! 共生成 {total} 个新文件")
        return

    # ── Qwen-TTS ──
    for voice in QWEN_VOICES:
        # 自动问候
        fname = f"greeting_qwen_{voice}.mp3"
        fpath = os.path.join(OUTPUT_DIR, fname)
        if not os.path.exists(fpath):
            print(f"[Qwen] 生成自动问候: {voice}")
            try:
                generate_qwen(AUTO_GREETING, voice, fpath)
                total += 1
            except Exception as e:
                print(f"[Qwen] 问候失败 {voice}: {e}")
            time.sleep(0.3)
        else:
            print(f"[Qwen] 跳过(已存在): {fname}")

        # 3句点击对话
        for i, text in enumerate(CLICK_DIALOGUES, 1):
            fname = f"click_{voice}_{i}.mp3"
            fpath = os.path.join(OUTPUT_DIR, fname)
            if not os.path.exists(fpath):
                print(f"[Qwen] 生成点击对话{i}: {voice}")
                try:
                    generate_qwen(text, voice, fpath)
                    total += 1
                except Exception as e:
                    print(f"[Qwen] 点击对话{i}失败 {voice}: {e}")
                time.sleep(0.3)
            else:
                print(f"[Qwen] 跳过(已存在): {fname}")

    print(f"\nDone! 共生成 {total} 个新文件 → {OUTPUT_DIR}/")


if __name__ == "__main__":
    main()
