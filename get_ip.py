# -*- coding: utf-8 -*-
"""获取当前电脑的局域网 IP 地址，方便配置小程序真机测试"""
import socket

def get_lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('114.114.114.114', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return None

if __name__ == '__main__':
    ip = get_lan_ip()
    if ip:
        print(f'当前局域网 IP: {ip}')
        print()
        print(f'小程序 app.js 应配置为:')
        print(f'  apiBaseUrl: "http://{ip}:8000"')
        print(f'  digitalHumanUrl: "http://{ip}:5000"')
        print()
        print(f'一键替换（在 Wechat 目录下执行）:')
        print(f'  修改 Wechat/app.js 中对应的两行即可')
    else:
        print('无法获取局域网 IP，请检查网络连接')
