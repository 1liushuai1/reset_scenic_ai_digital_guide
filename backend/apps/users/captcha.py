"""
图片验证码生成模块
使用 PIL 生成 4 位字母数字验证码，存入 Redis，有效期 5 分钟
"""
import io
import base64
import random
import uuid

from PIL import Image, ImageDraw, ImageFont, ImageFilter
from django.core.cache import cache

# 排除易混淆字符: 0/O/o, 1/I/l, 2/Z, 8/B
_CHARS = 'ACDEFGHJKMNPQRSTUVWXY345679'
_CAPTCHA_TTL = 300  # 5 分钟


def _random_color(start=0, end=128):
    return tuple(random.randint(start, end) for _ in range(3))


def _get_font(size=32):
    """尝试加载 TTF 字体，失败则回退到 Pillow 默认字体"""
    import sys, os
    if sys.platform == 'win32':
        candidates = [
            'C:/Windows/Fonts/arial.ttf',
            'C:/Windows/Fonts/Arial.ttf',
            'C:/Windows/Fonts/calibri.ttf',
            'C:/Windows/Fonts/msjh.ttf',
        ]
    else:
        candidates = [
            '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
            '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',
            '/System/Library/Fonts/Helvetica.ttc',
        ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def generate_captcha():
    """
    生成验证码图片，存入 Redis，返回 {captcha_key, captcha_image (base64 data URI)}
    """
    code = ''.join(random.choices(_CHARS, k=4))

    # 图片尺寸
    width, height = 120, 48
    image = Image.new('RGB', (width, height), (245, 245, 245))
    draw = ImageDraw.Draw(image)
    font = _get_font(32)

    # 背景噪点
    for _ in range(60):
        x, y = random.randint(0, width - 1), random.randint(0, height - 1)
        draw.point((x, y), fill=_random_color(150, 240))

    # 干扰线
    for _ in range(3):
        x1, y1 = random.randint(0, width // 3), random.randint(0, height)
        x2, y2 = random.randint(2 * width // 3, width), random.randint(0, height)
        draw.line((x1, y1, x2, y2), fill=_random_color(80, 160), width=1)

    # 绘制每个字符（带旋转偏移）
    for i, ch in enumerate(code):
        # 每个字符创建一个临时图像做旋转
        char_img = Image.new('RGBA', (36, 42), (0, 0, 0, 0))
        char_draw = ImageDraw.Draw(char_img)
        char_color = _random_color(20, 100)
        char_draw.text((4, 2), ch, font=font, fill=char_color)

        # 随机旋转 ±20°
        angle = random.randint(-20, 20)
        char_img = char_img.rotate(angle, expand=False, fillcolor=(0, 0, 0, 0))

        # 粘贴到主图
        x = 8 + i * 28 + random.randint(-3, 3)
        y = random.randint(0, 8)
        image.paste(char_img, (x, y), char_img)

    # 轻微模糊增加识别难度
    image = image.filter(ImageFilter.GaussianBlur(radius=0.4))

    # 保存到内存
    buf = io.BytesIO()
    image.save(buf, format='PNG')
    buf.seek(0)

    # 生成唯一 key 并存入 Redis
    captcha_key = uuid.uuid4().hex
    cache.set(f'captcha:{captcha_key}', code, timeout=_CAPTCHA_TTL)

    # 返回 base64 data URI
    b64 = base64.b64encode(buf.read()).decode('utf-8')
    return {
        'captcha_key': captcha_key,
        'captcha_image': f'data:image/png;base64,{b64}',
    }


def verify_captcha(captcha_key, captcha_code):
    """
    验证验证码，一次有效（验证后立即删除）
    返回 True/False
    """
    if not captcha_key or not captcha_code:
        return False
    redis_key = f'captcha:{captcha_key}'
    stored = cache.get(redis_key)
    if stored is None:
        return False
    # 删除 key，保证一次性使用
    cache.delete(redis_key)
    return stored.upper() == captcha_code.upper()
