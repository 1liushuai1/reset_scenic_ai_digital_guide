# -*- coding: utf-8 -*-
"""
生成微信小程序 Tab Bar 图标 — 实心圆风格
运行: python generate_icons.py
"""

import struct
import zlib
import os


def create_circle_png(width, height, color, bg=(255, 255, 255)):
    """创建一个实心圆 PNG，无渐变边缘"""
    def make_chunk(chunk_type, data):
        chunk = chunk_type + data
        crc = struct.pack('>I', zlib.crc32(chunk) & 0xFFFFFFFF)
        return struct.pack('>I', len(data)) + chunk + crc

    signature = b'\x89PNG\r\n\x1a\n'

    # IHDR: 8-bit RGB
    ihdr_data = struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)
    ihdr = make_chunk(b'IHDR', ihdr_data)

    # 像素数据
    raw_data = b''
    r, g, b = color
    br, bg_c, bb = bg
    cx, cy = width / 2.0, height / 2.0
    radius = width / 2.0 - 3  # 留 3px 边距

    for y in range(height):
        raw_data += b'\x00'  # filter byte (none)
        for x in range(width):
            dx = x - cx
            dy = y - cy
            dist = (dx * dx + dy * dy) ** 0.5
            if dist <= radius:
                raw_data += bytes([r, g, b])
            else:
                raw_data += bytes([bg_c, bg_c, bg_c])

    compressed = zlib.compress(raw_data)
    idat = make_chunk(b'IDAT', compressed)
    iend = make_chunk(b'IEND', b'')

    return signature + ihdr + idat + iend


def main():
    output_dir = os.path.join(os.path.dirname(__file__), 'images')
    os.makedirs(output_dir, exist_ok=True)

    # 主题色（深蓝绿）和灰色（未选中）
    primary = (27, 71, 88)      # #1B4758
    gray = (180, 175, 165)      # 暖灰，匹配页面文字色

    icons = {
        # 首页
        'tab-home.png':        primary,
        'tab-home-active.png':  primary,
        # AI导游
        'tab-chat.png':         gray,
        'tab-chat-active.png':  primary,
        # 热力图
        'tab-heatmap.png':      gray,
        'tab-heatmap-active.png': primary,
        # 我的
        'tab-profile.png':      gray,
        'tab-profile-active.png': primary,
    }

    for filename, color in icons.items():
        filepath = os.path.join(output_dir, filename)
        png_data = create_circle_png(81, 81, color)
        with open(filepath, 'wb') as f:
            f.write(png_data)
        print(f'[OK] {filename}')

    print(f'\nDone. {len(icons)} icons in {output_dir}')


if __name__ == '__main__':
    main()
