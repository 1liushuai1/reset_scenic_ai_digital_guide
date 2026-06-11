from flask import Flask, render_template, request, jsonify, send_file, redirect, url_for
from flask_cors import CORS
import edge_tts
import uuid
import os
import asyncio
import threading
import json
import subprocess
import torch
from datetime import datetime
import time
import re
import hashlib
import platform as _platform
from openai import OpenAI
from voice_emotion import extract_voice_emotion

app = Flask(__name__)
CORS(app)

# ═══════════════════════════════════════════════
# 加载 .env（保证与 Django 使用同一套配置）
# ═══════════════════════════════════════════════
_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_env_path = os.path.join(_project_root, ".env")
if os.path.exists(_env_path):
    with open(_env_path, "r", encoding="utf-8") as _f:
        for _line in _f:
            _line = _line.strip()
            if not _line or _line.startswith("#") or "=" not in _line:
                continue
            _key, _, _val = _line.partition("=")
            _key, _val = _key.strip(), _val.strip()
            if _key and _key not in os.environ:
                os.environ[_key] = _val

# ═══════════════════════════════════════════════
# JWT 鉴权装饰器（复用 Django SECRET_KEY）
# ═══════════════════════════════════════════════
import jwt as _jwt
from functools import wraps as _wraps

_JWT_SECRET = os.environ.get("DJANGO_SECRET_KEY", "insecure-dev-key-change-me")


def check_auth(f):
    """
    验证请求是否携带有效 JWT。
    - 有效 → 放行，request.user_id 记录用户ID
    - dummy → 放行，标记为游客
    - 无效/缺失 → 也放行当游客，不挡请求
    """
    @_wraps(f)
    def wrapper(*args, **kwargs):
        token = request.headers.get("Authorization", "").replace("JWT ", "")
        request.guest = True          # 默认游客
        if token and token != "dummy":
            try:
                payload = _jwt.decode(token, _JWT_SECRET, algorithms=["HS256"])
                request.user_id = payload.get("userid")
                request.guest = False
            except Exception:
                pass                 # 解析失败就当游客，不报错
        return f(*args, **kwargs)
    return wrapper

# ═══════════════════════════════════════════════
# 持久事件循环（避免每次 TTS 请求创建/销毁事件循环）
# ═══════════════════════════════════════════════
_loop = asyncio.new_event_loop()
_thread = threading.Thread(target=_loop.run_forever, daemon=True)
_thread.start()


def run_async(coro):
    """在持久事件循环中执行协程，同步等待结果返回。"""
    future = asyncio.run_coroutine_threadsafe(coro, _loop)
    return future.result()


# 获取当前文件所在目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 创建必要的文件夹
AUDIO_DIR = os.path.join(BASE_DIR, "generated_audio")
TEMP_DIR = os.path.join(BASE_DIR, "temp_audio")
os.makedirs(AUDIO_DIR, exist_ok=True)
os.makedirs(TEMP_DIR, exist_ok=True)

# ═══════════════════════════════════════════════
# TTS 缓存清理（超过 3 天的音频文件自动删除）
# ═══════════════════════════════════════════════
_TTS_CACHE_DAYS = 3
_tts_last_cleanup = 0


def cleanup_old_audio():
    """删除超过 _TTS_CACHE_DAYS 天的 TTS 缓存文件。每 30 分钟最多完整扫描一次。"""
    import time as _time
    global _tts_last_cleanup
    now = _time.time()
    if now - _tts_last_cleanup < 1800:   # 30分钟间隔
        return
    _tts_last_cleanup = now

    try:
        deadline = now - _TTS_CACHE_DAYS * 86400
        count, cleaned = 0, 0
        for fname in os.listdir(AUDIO_DIR):
            fpath = os.path.join(AUDIO_DIR, fname)
            if not fname.endswith('.mp3'):
                continue
            count += 1
            if os.path.getmtime(fpath) < deadline:
                os.remove(fpath)
                cleaned += 1
        if cleaned:
            print(f"[TTS缓存] 清理了 {cleaned} 个过期音频，当前共 {count} 个文件")
    except Exception:
        pass   # 清理失败不影响主流程


# 启动时清理一次
cleanup_old_audio()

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

# ================== TTS 提供者配置（Edge-TTS / Qwen3-TTS 共存） ==================
from tts_provider import create_tts_synthesizer, EdgeTTSSynthesizer, QwenTTSSynthesizer

_tts_provider_name = os.environ.get("TTS_PROVIDER", "edge_tts")   # edge_tts | qwen_tts
_dashscope_key = os.environ.get("DASHSCOPE_API_KEY", "")
_tts_synthesizer = create_tts_synthesizer(
    provider=_tts_provider_name,
    audio_dir=AUDIO_DIR,
    api_key=_dashscope_key,
)
VALID_VOICES = _tts_synthesizer.valid_voices()
DEFAULT_VOICE = _tts_synthesizer.default_voice()
print(f"[TTS] 当前提供者: {_tts_provider_name} | 可用音色: {len(VALID_VOICES)} 个")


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


@app.route('/scenic-detail')
def scenic_detail():
    return render_template('scenic_detail.html')


@app.route('/map-viewer')
def map_viewer():
    """景区地图查看器（navigate 页面 iframe 嵌入使用）"""
    return render_template('map-viewer.html')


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


# ========== TTS 配置查询接口 ==========
@app.route('/api/tts/config', methods=['GET'])
@check_auth
def tts_config():
    """返回当前 TTS 提供者及其可用的音色列表"""
    return jsonify({
        'provider': _tts_provider_name,
        'default_voice': DEFAULT_VOICE,
        'voices': [{'id': vid, 'name': vname} for vid, vname in VALID_VOICES.items()],
    })


# ========== 独立的 TTS 接口（带内容哈希缓存） ==========
@app.route('/api/tts', methods=['POST'])
@check_auth
def tts():
    """文本转语音接口，基于内容哈希缓存，避免重复合成"""
    cleanup_old_audio()   # 顺便清理过期缓存文件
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
        tmp_path = filepath + ".tmp"
        try:
            _tts_synthesizer.synthesize(text_cleaned, voice_id, tmp_path)
            # 原子重命名：只有完全写入成功才替换为正式缓存文件
            os.replace(tmp_path, filepath)
            tts_end = time.time()
            print(f"[性能] {_tts_synthesizer.provider_name} 生成音频耗时: {tts_end - tts_start:.2f}s")
        except Exception as e:
            # 清理可能残留的临时文件
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
            print("=" * 50)
            print(f"{_tts_synthesizer.provider_name} 调用失败，详细错误信息：:")
            print(f"异常类型: {type(e).__name__}")
            print(f"异常内容: {e}")
            traceback.print_exc()
            print("=" * 50)
            return jsonify({'success': False, 'error': f'TTS 失败: {str(e)}'}), 500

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
@check_auth
def speech_to_text():
    """FunASR 语音识别接口"""
    total_start = time.time()
    temp_webm = None
    temp_wav = None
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

        # ---- P3: 语音情感特征提取（多模态） ----
        voice_emotion = extract_voice_emotion(temp_wav)
        print(f"语音情感: {voice_emotion.get('emotion')}/{voice_emotion.get('intensity')} "
              f"| 声学特征: {voice_emotion.get('features', {})}")

        if not recognized_text:
            recognized_text = "抱歉，没有识别到语音内容"

        total_elapsed = time.time() - total_start
        print(f"[耗时] /api/speech-to-text 总耗时: {total_elapsed:.2f}s (ffmpeg={ffmpeg_elapsed:.2f}s, asr={asr_elapsed:.2f}s)")

        return jsonify({
            'success': True,
            'text': recognized_text,
            'voice_emotion': voice_emotion,
        })

    except subprocess.TimeoutExpired:
        print(f"ffmpeg 执行超时")
        return jsonify({'success': False, 'error': '音频转换超时'}), 500
    except Exception as e:
        print(f"语音识别错误: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500
    finally:
        # 无论成功或失败，清理临时文件
        if temp_webm and os.path.exists(temp_webm):
            try:
                os.remove(temp_webm)
            except Exception:
                pass
        if temp_wav and os.path.exists(temp_wav):
            try:
                os.remove(temp_wav)
            except Exception:
                pass


if __name__ == '__main__':
    print("=" * 60)
    print("AI数字人导游系统启动")
    print(f"项目目录: {BASE_DIR}")
    print(f"FunASR 状态: {'✓ 可用' if FUNASR_AVAILABLE else '✗ 不可用'}")
    print(f"ffmpeg 状态: {'✓ 可用' if FFMPEG_PATH and os.path.exists(FFMPEG_PATH) else '✗ 不可用'}")
    print(f"访问地址: http://127.0.0.1:5000")
    print(f"局域网地址: http://0.0.0.0:5000")
    print("=" * 60)
    app.run(debug=True, host='0.0.0.0', port=5000)