# -*- coding: utf-8 -*-
"""
生成微信小程序 Tab Bar 图标
运行此脚本生成 6 个 PNG 图标（81x81 像素）
"""

import struct
import zlib
import os

def create_png(width, height, color):
    """创建一个纯色矩形 PNG（带圆角效果的简单图标）"""
    def make_chunk(chunk_type, data):
        chunk = chunk_type + data
        return struct.pack('>I', len(data)) + chunk + struct.pack('>I', zlib.crc32(chunk) & 0xFFFFFFFF)

    # PNG 签名
    signature = b'\x89PNG\r\n\x1a\n'

    # IHDR
    ihdr_data = struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)
    ihdr = make_chunk(b'IHDR', ihdr_data)

    # IDAT - 像素数据
    raw_data = b''
    r, g, b = color
    for y in range(height):
        raw_data += b'\x00'  # filter byte
        for x in range(width):
            # 简单的圆角/圆形效果（在边缘区域使用白色/透明）
            cx, cy = width // 2, height // 2
            dist = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
            radius = width // 2 - 2

            if dist < radius - 4:
                raw_data += bytes([r, g, b])
            elif dist < radius:
                # 边缘渐变
                alpha = (radius - dist) / 4
                raw_data += bytes([
                    int(r * alpha + 255 * (1 - alpha)),
                    int(g * alpha + 255 * (1 - alpha)),
                    int(b * alpha + 255 * (1 - alpha)),
                ])
            else:
                raw_data += b'\xff\xff\xff'  # 白色背景

    compressed = zlib.compress(raw_data)
    idat = make_chunk(b'IDAT', compressed)

    # IEND
    iend = make_chunk(b'IEND', b'')

    return signature + ihdr + idat + iend


def main():
    output_dir = os.path.join(os.path.dirname(__file__), 'images')
    os.makedirs(output_dir, exist_ok=True)

    # 图标定义：(文件名, 颜色)
    icons = {
        'tab-home.png': (26, 92, 122),         # 首页 - 深蓝绿
        'tab-home-active.png': (26, 92, 122),   # 首页-选中
        'tab-chat.png': (200, 200, 200),        # AI导游 - 灰色
        'tab-chat-active.png': (26, 92, 122),   # AI导游-选中
        'tab-profile.png': (200, 200, 200),     # 我的 - 灰色
        'tab-profile-active.png': (26, 92, 122),# 我的-选中
    }

    for filename, color in icons.items():
        filepath = os.path.join(output_dir, filename)
        png_data = create_png(81, 81, color)
        with open(filepath, 'wb') as f:
            f.write(png_data)
        print(f'[OK] Generated: {filepath}')

    print(f'\nTotal: {len(icons)} icons in {output_dir}')
    print('Tip: Replace these placeholder icons with designer-made ones.')


if __name__ == '__main__':
    main()
