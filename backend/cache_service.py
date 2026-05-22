"""
缓存服务层 — 基于 Django Redis Cache 的增强封装

防护策略：
  - 缓存穿透 (Penetration) → 空值缓存，防止恶意查询打穿到 DB
  - 缓存击穿 (Breakdown)  → 互斥锁，热点 key 过期时只放一个请求去查 DB
  - 缓存雪崩 (Avalanche)  → 随机 TTL 偏移，避免大量 key 同时过期

用法:
    from cache_service import cache_service

    # 基础用法（防穿透）
    user = cache_service.get_or_set(
        f"user:{user_id}",
        lambda: TUser.objects.get(pk=user_id),
        timeout=1800
    )

    # 热点 key 用法（防击穿）
    data = cache_service.get_or_set_hot(
        f"dashboard:{date}",
        lambda: compute_dashboard(date),
        timeout=300
    )

    # 初始化后自动预热
    cache_service.warmup([
        "scenic_knowledge:count",
        "digital_human:config",
    ], fetcher_map)
"""

import hashlib
import random
import threading
import time
from functools import wraps

from django.core.cache import cache


# 空值标记（区分"缓存了 None"和"没缓存"）
_NULL_MARKER = "__CACHE_NULL__"

# 本地互斥锁字典（进程内锁，配合 Redis 分布式锁使用）
_local_locks = {}
_locks_lock = threading.Lock()


class CacheService:
    """带防护机制的缓存服务"""

    def __init__(self, default_timeout=3600, null_ttl=300):
        self.default_timeout = default_timeout
        self.null_ttl = null_ttl  # 空值缓存时间

    # ========================= 基础 Key 工具 =========================

    @staticmethod
    def make_key(*parts):
        """拼接缓存 key"""
        return ":".join(str(p) for p in parts)

    @staticmethod
    def make_key_md5(prefix, raw_string):
        """MD5 摘要 key，适合长文本查询"""
        h = hashlib.md5(raw_string.encode()).hexdigest()
        return f"{prefix}:{h}"

    # ========================= TTL 工具 =========================

    def _with_jitter(self, ttl, jitter_ratio=0.15):
        """给 TTL 加随机偏移（防雪崩）"""
        if ttl is None:
            ttl = self.default_timeout
        delta = int(ttl * jitter_ratio)
        return ttl + random.randint(-delta, delta)

    # ========================= 基础读/写 =========================

    def get(self, key):
        """读取缓存，自动解包空值标记。Redis 故障时静默返回 None。"""
        try:
            val = cache.get(key)
        except Exception:
            return None
        if val == _NULL_MARKER:
            return None
        return val

    def set(self, key, value, timeout=None):
        """写入缓存，带随机 TTL。Redis 故障时静默跳过。"""
        try:
            ttl = self._with_jitter(timeout)
            cache.set(key, value, ttl)
        except Exception:
            pass

    def delete(self, key):
        """删除缓存"""
        try:
            cache.delete(key)
        except Exception:
            pass

    # ========================= 防穿透: get_or_set =========================

    def get_or_set(self, key, fetch_func, timeout=None):
        """
        读取缓存，未命中则调用 fetch_func 查 DB 并回写。
        自动缓存 None 值（防穿透），有效期较短。
        """
        val = self.get(key)
        if val is not None:
            return val

        # 检查是否有空值标记（缓存穿透防护）
        if cache.get(key) == _NULL_MARKER:
            return None

        # 查数据库
        result = fetch_func()

        if result is None or result == []:
            # 空值缓存（防穿透），短 TTL
            cache.set(key, _NULL_MARKER, self._with_jitter(self.null_ttl))
        else:
            self.set(key, result, timeout)

        return result

    # ========================= 防击穿: 互斥锁 =========================

    def _acquire_lock(self, lock_key, ttl=30):
        """Redis 分布式锁（SET NX EX），故障时返回 False"""
        try:
            return cache.add(lock_key, "1", ttl)
        except Exception:
            return False

    def _release_lock(self, lock_key):
        """释放分布式锁"""
        try:
            cache.delete(lock_key)
        except Exception:
            pass

    def _get_local_lock(self, key):
        """获取进程内锁（同一进程的请求排队用）"""
        with _locks_lock:
            if key not in _local_locks:
                _local_locks[key] = threading.Lock()
            return _local_locks[key]

    def get_or_set_hot(self, key, fetch_func, timeout=None, lock_ttl=30, retry_wait=0.15, max_retries=20):
        """
        热点 key 专用：加分布式锁 + 本地锁双重保护。
        缓存过期瞬间，只有一个请求去查 DB，其余等待或返回过期数据。

        Args:
            key: 缓存 key
            fetch_func: DB 查询回调
            timeout: 缓存 TTL
            lock_ttl: 锁最大持有时间
            retry_wait: 等待重试间隔
            max_retries: 最大重试次数
        """
        # 1. 先读缓存
        val = self.get(key)
        if val is not None:
            return val
        if cache.get(key) == _NULL_MARKER:
            return None

        lock_key = f"lock:{key}"
        local_lock = self._get_local_lock(key)

        # 2. 尝试获取分布式锁
        if self._acquire_lock(lock_key, lock_ttl):
            with local_lock:
                try:
                    # 双重检查：拿到锁后再读一次缓存
                    val = self.get(key)
                    if val is not None:
                        return val
                    if cache.get(key) == _NULL_MARKER:
                        return None

                    result = fetch_func()
                    if result is None or result == []:
                        cache.set(key, _NULL_MARKER, self._with_jitter(self.null_ttl))
                    else:
                        self.set(key, result, timeout)
                    return result
                finally:
                    self._release_lock(lock_key)
        else:
            # 3. 没拿到锁 → 等待 + 重试读缓存
            for i in range(max_retries):
                time.sleep(retry_wait)
                val = self.get(key)
                if val is not None:
                    return val
                if cache.get(key) == _NULL_MARKER:
                    return None
            # 最终降级：直接查 DB
            result = fetch_func()
            if result is not None and result != []:
                self.set(key, result, timeout)
            return result

    # ========================= 预热 =========================

    def warmup(self, key_fetcher_map: dict):
        """
        预热缓存（启动时调用）。
        key_fetcher_map: {key: fetch_func, ...}
        """
        for key, fetch_func in key_fetcher_map.items():
            try:
                if self.get(key) is None:
                    result = fetch_func()
                    if result is not None:
                        self.set(key, result)
            except Exception as e:
                print(f"[CacheService] 预热失败 {key}: {e}")

    # ========================= 批量操作 =========================

    def get_many(self, keys: list):
        """批量读取"""
        result = {}
        for k in keys:
            v = self.get(k)
            if v is not None:
                result[k] = v
        return result

    def delete_pattern(self, pattern: str):
        """
        按模式删除（需要 Redis 底层支持）。
        使用 django-redis 的底层客户端。
        """
        try:
            client = cache.client.get_client()
            keys = list(client.scan_iter(match=f"*{pattern}*", count=100))
            if keys:
                client.delete(*keys)
            return len(keys)
        except Exception as e:
            print(f"[CacheService] delete_pattern 失败: {e}")
            return 0

    # ========================= 装饰器 =========================

    def cached(self, key_prefix, timeout=None):
        """函数结果缓存装饰器"""

        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                key = self.make_key(key_prefix, *args, *(f"{k}={v}" for k, v in sorted(kwargs.items())))
                return self.get_or_set(key, lambda: func(*args, **kwargs), timeout)

            return wrapper

        return decorator


# 模块级单例
cache_service = CacheService()
