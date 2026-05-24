from flask import Flask, render_template, request, jsonify, send_file, redirect, url_for
from flask_cors import CORS
import edge_tts
import uuid
import os
import asyncio
import json
import subprocess
import torch
from datetime import datetime
import time
import re
import hashlib
import platform as _platform

app = Flask(__name__)
CORS(app)

# 获取当前文件所在目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 创建必要的文件夹
AUDIO_DIR = os.path.join(BASE_DIR, "generated_audio")
TEMP_DIR = os.path.join(BASE_DIR, "temp_audio")
os.makedirs(AUDIO_DIR, exist_ok=True)
os.makedirs(TEMP_DIR, exist_ok=True)

# ================== ffmpeg 路径配置（跨平台） ==================
_ffmpeg_exe = "ffmpeg.exe" if _platform.system() == "Windows" else "ffmpeg"
_local_ffmpeg = os.path.join(BASE_DIR, "ffmpeg", "bin", _ffmpeg_exe)

# 也检查系统 PATH 中的 ffmpeg（Linux/Mac 常见）
import shutil as _shutil
_system_which = _shutil.which("ffmpeg") or _shutil.which("ffmpeg.exe")

if os.path.exists(_local_ffmpeg):
    FFMPEG_PATH = _local_ffmpeg
    print(f"✓ 使用项目内 ffmpeg: {FFMPEG_PATH}")
elif _system_which:
    FFMPEG_PATH = _system_which
    print(f"✓ 使用系统 ffmpeg: {FFMPEG_PATH}")
else:
    FFMPEG_PATH = None
    print(f"⚠️ 未找到 ffmpeg，运行 python download_models.py --ffmpeg-only 可自动下载")

# 确保 FunASR 内部调用 ffmpeg 时能找到（将 ffmpeg 所在目录加入 PATH）
if FFMPEG_PATH and os.path.exists(FFMPEG_PATH):
    _ffmpeg_bin_dir = os.path.dirname(FFMPEG_PATH)
    if _ffmpeg_bin_dir not in os.environ.get("PATH", ""):
        os.environ["PATH"] = _ffmpeg_bin_dir + os.pathsep + os.environ.get("PATH", "")
        print(f"✓ 已添加 ffmpeg 到 PATH: {_ffmpeg_bin_dir}")

# ================== FunASR 语音识别配置 ==================
FUNASR_AVAILABLE = False
funasr_model = None

# 景区专有名词（作为 FunASR 热词提高识别精度）
SCENIC_HOTWORDS = (
    "灵山大佛 灵山胜境 梵宫 九龙灌浴 五印坛城 降魔壁 "
    "阿育王柱 天下第一掌 百子戏弥勒 灵山 大佛 梵音 拈花湾 "
    "赵朴初 玄奘 佛陀 弥勒 观音 文殊 普贤 地藏 "
    "华严经 法华经 金刚经 心经 大藏经 "
    "灵山精舍 万佛殿 卧佛 天王殿 大雄宝殿 藏经楼"
)

print("=" * 50)
print("正在加载 FunASR 模型...")

try:
    from funasr import AutoModel
    if torch.cuda.is_available():
        device = "cuda:0"
        print(f"✓ 使用 GPU: {torch.cuda.get_device_name(0)}")
    else:
        device = "cpu"
        print("✓ 使用 CPU 模式")

    funasr_model = AutoModel(
        model="iic/speech_seaco_paraformer_large_asr_nat-zh-cn-16k-common-vocab8404-pytorch",
        vad_model="iic/speech_fsmn_vad_zh-cn-16k-common-pytorch",
        punc_model="iic/punc_ct-transformer_zh-cn-common-vocab272727-pytorch",
        device=device,
    )
    FUNASR_AVAILABLE = True
    print("✓ FunASR 模型加载成功！")
except ImportError:
    print("✗ FunASR 未安装，请运行: pip install funasr")
except Exception as e:
    print(f"✗ FunASR 加载失败: {e}")

print("=" * 50)

# ================== 景区知识库 ==================
SCENE_KNOWLEDGE = {
    "景区历史": "我们的景区始建于唐代，距今已有1300多年历史，是国家级文物保护单位。",
    "景点介绍": "景区内有著名景点20余处，包括古建筑群、山水景观和人文遗迹。",
    "游览路线": "推荐路线：南门进入 → 主殿参观 → 东侧园林 → 山顶观景台 → 北门出口，全程约2-3小时。",
    "美食推荐": "景区周边有特色小吃街，推荐尝试当地的传统糕点、特色面食和手工茶饮。",
    "拍照打卡": "热门打卡点：古桥倒影、观景台日出、竹林小径、古建筑红墙。",
    "门票价格": "成人票60元，学生票30元，老人儿童半价。",
    "开放时间": "每天8:00-18:00，节假日正常开放。",
    "交通方式": "可乘坐公交1路、2路到景区站下车，或自驾前往（有停车场）。"
}

# ================== 音色配置 ==================
VALID_VOICES = {
    "zh-CN-XiaoxiaoNeural": "晓晓 - 标准女声",
    "zh-CN-XiaoyiNeural": "晓伊 - 活泼女声",
    "zh-CN-XiaochenNeural": "晓辰 - 温柔女声",
    "zh-CN-XiaohanNeural": "晓涵 - 甜美女声",
    "zh-CN-YunxiNeural": "云希 - 年轻男声",
    "zh-CN-YunjianNeural": "云健 - 新闻男声",
    "zh-CN-YunyangNeural": "云扬 - 深沉男声",
}
DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"


def clean_markdown(text: str) -> str:
    """移除常见的 Markdown 标记，保留纯文本"""
    text = re.sub(r'\*{1,2}(.*?)\*{1,2}', r'\1', text)
    text = re.sub(r'`(.*?)`', r'\1', text)
    text = re.sub(r'\[(.*?)\]\(.*?\)', r'\1', text)
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^[\*\-\+]\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^\d+\.\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^-{3,}$', '', text, flags=re.MULTILINE)
    return text.strip()


def get_scene_reply(question):
    question_lower = question.lower()
    keywords_map = {
        "历史": "景区历史", "介绍": "景点介绍", "景点": "景点介绍",
        "路线": "游览路线", "美食": "美食推荐", "拍照": "拍照打卡",
        "门票": "门票价格", "开放": "开放时间", "交通": "交通方式",
        "怎么走": "游览路线", "有什么好玩的": "景点介绍", "特色": "景点介绍"
    }
    for key, value in keywords_map.items():
        if key in question_lower:
            return SCENE_KNOWLEDGE.get(value, "感谢您的提问！")
    if len(question) < 5:
        return "您好！请问想了解景区的什么信息呢？我可以为您介绍历史、景点、路线、美食等内容。"
    return f"感谢您的问题！关于「{question}」，您可以询问景区历史、景点介绍、游览路线、美食推荐等信息。"


@app.route('/')
@app.route('/login')
def index():
    return render_template('login.html')


@app.route('/guide')
def guide():
    return render_template('index.html')


@app.route('/navigate')
def navigate():
    return render_template('navigate.html')


@app.route('/profile')
def profile():
    return render_template('profile.html')


@app.route('/register')
def register_page():
    return render_template('register.html')


@app.route('/preview')
def preview():
    """数字人模型预览（管理后台 iframe 嵌入使用）"""
    model = request.args.get('model', 'Hiyori')
    return render_template('preview.html', model=model)


@app.route('/static/<path:filename>')
def serve_static(filename):
    from flask import send_from_directory
    return send_from_directory('static', filename)


@app.route('/audio/<filename>')
def get_audio(filename):
    filepath = os.path.join(AUDIO_DIR, filename)
    if os.path.exists(filepath):
        return send_file(filepath, mimetype='audio/mpeg')
    return "文件不存在", 404


@app.route('/api/chat', methods=['POST'])
def chat():
    try:
        data = request.get_json()
        message = data.get('message', '').strip()
        history = data.get('history', [])
        voice_id = data.get('voice_id', DEFAULT_VOICE)
        if voice_id not in VALID_VOICES:
            voice_id = DEFAULT_VOICE
        print(f"收到问题: {message}")
        print(f"使用音色: {voice_id}")
        reply = get_scene_reply(message)
        reply_clean = clean_markdown(reply)
        unique_id = uuid.uuid4().hex
        filename = f"{unique_id}.mp3"
        filepath = os.path.join(AUDIO_DIR, filename)
        async def generate():
            communicate = edge_tts.Communicate(reply_clean, voice_id)
            await communicate.save(filepath)
        asyncio.run(generate())
        new_history = history + [
            {"role": "user", "content": message},
            {"role": "assistant", "content": reply}
        ]
        if len(new_history) > 50:
            new_history = new_history[-50:]
        return jsonify({
            'success': True,
            'reply': reply,
            'audio_url': f"/audio/{filename}",
            'history': new_history
        })
    except Exception as e:
        print(f"问答接口错误: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# ========== 独立的 TTS 接口（带内容哈希缓存） ==========
@app.route('/api/tts', methods=['POST'])
def tts():
    """文本转语音接口，基于内容哈希缓存，避免重复合成"""
    import traceback
    total_start = time.time()
    try:
        parse_start = time.time()
        data = request.get_json()
        text = data.get('text', '').strip()
        voice_id = data.get('voice_id', DEFAULT_VOICE)
        parse_end = time.time()
        print(f"[性能] 接收请求→解析参数: {parse_end - parse_start:.2f}s")

        if not text:
            return jsonify({'success': False, 'error': '文本为空'}), 400

        # 清洗 Markdown
        text_cleaned = clean_markdown(text)
        print(f"[TTS调试] 原始文本: {text[:100]}...")
        print(f"[TTS调试] 清洗后文本: {text_cleaned[:100]}...")

        if voice_id not in VALID_VOICES:
            voice_id = DEFAULT_VOICE
            print(f"[TTS调试] 音色无效，已切换为默认: {voice_id}")

        # 根据清洗后的文本和音色生成唯一文件名
        content_hash = hashlib.md5(f"{text_cleaned}_{voice_id}".encode()).hexdigest()
        filename = f"{content_hash}.mp3"
        filepath = os.path.join(AUDIO_DIR, filename)

        # 检查缓存
        if os.path.exists(filepath):
            cache_end = time.time()
            print(f"[性能] TTS 缓存命中: {filename}")
            total_end = time.time()
            print(f"[性能] /api/tts 总耗时 (缓存命中): {total_end - total_start:.2f}s")
            return jsonify({'success': True, 'audio_url': f'/audio/{filename}', 'cached': True})

        print(f"[性能] 缓存未命中，开始合成音频...")
        tts_start = time.time()
        try:
            async def generate():
                communicate = edge_tts.Communicate(text_cleaned, voice_id)
                await communicate.save(filepath)

            asyncio.run(generate())
            tts_end = time.time()
            print(f"[性能] 调用 Edge‑TTS 生成音频耗时: {tts_end - tts_start:.2f}s")
        except Exception as e:
            print("=" * 50)
            print("Edge-TTS 调用失败，详细错误信息：")
            print(f"异常类型: {type(e).__name__}")
            print(f"异常内容: {e}")
            traceback.print_exc()
            print("=" * 50)
            return jsonify({'success': False, 'error': f'Edge-TTS 失败: {str(e)}'}), 500

        total_end = time.time()
        print(f"[性能] /api/tts 总耗时 (首次合成): {total_end - total_start:.2f}s")
        return jsonify({'success': True, 'audio_url': f'/audio/{filename}', 'cached': False})

    except Exception as e:
        print("=" * 50)
        print("TTS 接口顶层异常：")
        print(f"异常类型: {type(e).__name__}")
        print(f"异常内容: {e}")
        traceback.print_exc()
        print("=" * 50)
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/speech-to-text', methods=['POST'])
def speech_to_text():
    """FunASR 语音识别接口"""
    total_start = time.time()
    try:
        if 'audio' not in request.files:
            return jsonify({'success': False, 'error': 'No audio file'}), 400

        audio_file = request.files['audio']

        if not FUNASR_AVAILABLE:
            return jsonify({'success': False, 'error': 'FunASR 模型未加载'}), 500

        if not FFMPEG_PATH or not os.path.exists(FFMPEG_PATH):
            return jsonify({'success': False, 'error': f'ffmpeg 不存在: {FFMPEG_PATH}'}), 500

        temp_webm = os.path.join(TEMP_DIR, f"temp_{uuid.uuid4().hex}.webm")
        audio_file.save(temp_webm)
        file_size = os.path.getsize(temp_webm)
        print(f"保存音频: {temp_webm}, 大小: {file_size} bytes")

        if file_size < 1000:
            print(f"警告: 音频文件过小")

        temp_wav = temp_webm.replace('.webm', '.wav')
        cmd = [FFMPEG_PATH, '-i', temp_webm, '-ar', '16000', '-ac', '1', '-c:a', 'pcm_s16le', '-y', temp_wav]
        ffmpeg_start = time.time()
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        ffmpeg_elapsed = time.time() - ffmpeg_start
        print(f"[耗时] ffmpeg 转换: {ffmpeg_elapsed:.2f}s")

        if result.returncode != 0:
            print(f"ffmpeg 转换失败: {result.stderr}")
            if os.path.exists(temp_webm):
                os.remove(temp_webm)
            return jsonify({'success': False, 'error': '音频格式转换失败'}), 500

        print(f"转换成功: {temp_wav}")

        print("开始 FunASR 识别...")
        asr_start = time.time()
        asr_result = funasr_model.generate(
            input=temp_wav,
            hotword=SCENIC_HOTWORDS,
        )
        asr_elapsed = time.time() - asr_start
        print(f"[耗时] FunASR 识别: {asr_elapsed:.2f}s")

        recognized_text = asr_result[0]["text"].strip() if asr_result else ""
        print(f"识别结果: {recognized_text}")

        if os.path.exists(temp_webm):
            os.remove(temp_webm)
        if os.path.exists(temp_wav):
            os.remove(temp_wav)

        if not recognized_text:
            recognized_text = "抱歉，没有识别到语音内容"

        total_elapsed = time.time() - total_start
        print(f"[耗时] /api/speech-to-text 总耗时: {total_elapsed:.2f}s (ffmpeg={ffmpeg_elapsed:.2f}s, asr={asr_elapsed:.2f}s)")

        return jsonify({'success': True, 'text': recognized_text})

    except subprocess.TimeoutExpired:
        print(f"ffmpeg 执行超时")
        return jsonify({'success': False, 'error': '音频转换超时'}), 500
    except Exception as e:
        print(f"语音识别错误: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500


if __name__ == '__main__':
    print("=" * 60)
    print("AI数字人导游系统启动")
    print(f"项目目录: {BASE_DIR}")
    print(f"FunASR 状态: {'✓ 可用' if FUNASR_AVAILABLE else '✗ 不可用'}")
    print(f"ffmpeg 状态: {'✓ 可用' if FFMPEG_PATH and os.path.exists(FFMPEG_PATH) else '✗ 不可用'}")
    print(f"访问地址: http://127.0.0.1:5000")
    print("=" * 60)
    app.run(debug=True, host='127.0.0.1', port=5000)