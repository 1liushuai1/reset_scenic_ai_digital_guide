import time
from django.apps import AppConfig


class ChatConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.chat'

    def ready(self):
        """启动时预热 embedding 模型，避免第一个请求冷启动等待"""
        try:
            from embedding_provider import get_embedding

            print("[启动] 正在预热 embedding 模型...", flush=True)
            t0 = time.time()
            get_embedding("预热")
            elapsed = time.time() - t0
            print(f"[启动] embedding 模型预热完成 ({elapsed:.1f}s)", flush=True)
        except Exception as e:
            print(f"[启动] embedding 模型预热失败: {e}", flush=True)
