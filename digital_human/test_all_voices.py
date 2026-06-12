#!/usr/bin/env python3
"""批量生成所有 Qwen-TTS 音色试听音频"""
import os, sys, requests, time

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(__file__))

from dotenv import load_dotenv
load_dotenv(os.path.join("..", ".env"), override=True)

API_KEY = os.environ.get("DASHSCOPE_API_KEY", "")
if not API_KEY:
    print("错误：未配置 DASHSCOPE_API_KEY")
    sys.exit(1)

ALL_VOICES = [
    # 女声 (24)
    "Cherry", "Serena", "Chelsie", "Vivian", "Maia",
    "Bella", "Jennifer", "Katerina", "Mia", "Bellona",
    "Bunny", "Nini", "Seren", "Stella", "Sonrisa",
    "Dolce", "Ono Anna", "Momo", "Moon", "Mochi",
    "Ebona", "Pip", "Sohee",
    # 男声 (15)
    "Ethan", "Kai", "Ryan", "Aiden", "Eldric Sage",
    "Vincent", "Neil", "Arthur", "Elias", "Nofish",
    "Emilien", "Radio Gol", "Alek", "Lenn", "Andre",
    "Bodega",
]

TEXT = "欢迎来到灵山胜境，有什么可以帮助您的吗"

OUTPUT_DIR = os.path.join("static", "preview")
os.makedirs(OUTPUT_DIR, exist_ok=True)

API_URL = "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation"

for i, voice in enumerate(ALL_VOICES):
    filename = f"qwen_{voice}.mp3"
    filepath = os.path.join(OUTPUT_DIR, filename)

    if os.path.exists(filepath):
        print(f"[{i+1:02d}/{len(ALL_VOICES)}] {voice:10s} — 已存在，跳过")
        continue

    body = {
        "model": "qwen3-tts-flash",
        "input": {
            "text": TEXT,
            "voice": voice,
            "language_type": "Chinese",
        },
    }

    try:
        resp = requests.post(
            API_URL,
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json",
            },
            json=body,
            timeout=60,
        )
        if resp.status_code != 200:
            body = resp.text[:200]
            print(f"[{i+1:02d}/{len(ALL_VOICES)}] {voice:10s} -- 失败 {resp.status_code}: {body}")
            continue
        result = resp.json()

        if result.get("code") and result["code"] != "":
            print(f"[{i+1:02d}/{len(ALL_VOICES)}] {voice:10s} -- 失败: {result.get('message', '?')}")
            continue

        audio_url = result["output"]["audio"]["url"]
        audio_data = requests.get(audio_url, timeout=30).content

        with open(filepath, "wb") as f:
            f.write(audio_data)

        print(f"[{i+1:02d}/{len(ALL_VOICES)}] {voice:10s} -- OK")

    except Exception as e:
        print(f"[{i+1:02d}/{len(ALL_VOICES)}] {voice:10s} — 异常: {e}")

    time.sleep(0.3)  # 避免限流

print(f"\nDone! Audio files saved to {OUTPUT_DIR}/")
