#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
可插拔的 embedding 接口
支持本地模型和商业 API
"""

import os
import time
from abc import ABC, abstractmethod
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)

# 全局 embedding provider 实例
_current_provider = None


class EmbeddingProvider(ABC):
    """Embedding 提供者抽象基类"""

    @abstractmethod
    def get_embedding(self, text: str) -> List[float]:
        pass

    @abstractmethod
    def get_dimension(self) -> int:
        pass


class LocalEmbeddingProvider(EmbeddingProvider):
    """本地 embedding 提供者，使用 sentence-transformers 模型（类变量缓存，全局唯一）"""

    # 类变量：所有实例共享
    _shared_model = None
    _shared_dimension = None

    def __init__(self, model_name: str = 'BAAI/bge-small-zh'):
        """
        初始化本地 embedding 提供者

        Args:
            model_name: sentence-transformers 模型名称
        """
        self.model_name = model_name

    @staticmethod
    def _resolve_local_path(model_name: str) -> str:
        """
        将模型名解析为本地缓存路径（强制离线，不走网络）。
        download_models.py --embedding 已将模型下载到 HF_HOME，
        这里直接定位缓存目录，避免 SentenceTransformer 联网验证。
        """
        hf_home = os.environ.get("HF_HOME", "")
        model_dir_name = "models--" + model_name.replace("/", "--")

        # 先检查是否有下载中断的残留文件
        if hf_home:
            blobs_dir = os.path.join(hf_home, "hub", model_dir_name, "blobs")
            if os.path.exists(blobs_dir):
                incomplete = [f for f in os.listdir(blobs_dir) if f.endswith(".incomplete")]
                if incomplete:
                    raise RuntimeError(
                        f"检测到不完整的模型缓存（{len(incomplete)} 个下载中断的残留文件）。\n"
                        f"请运行: python download_models.py --embedding\n"
                        f"缓存目录: {blobs_dir}"
                    )

        try:
            from huggingface_hub import snapshot_download
            local_path = snapshot_download(
                model_name,
                local_files_only=True,
            )
            return local_path
        except ImportError:
            raise RuntimeError(
                f"未安装 huggingface_hub，无法使用本地 embedding 模型。\n"
                f"请运行: pip install huggingface_hub"
            )
        except Exception as e:
            raise RuntimeError(
                f"未找到本地缓存的 embedding 模型 '{model_name}'。\n"
                f"请先运行: python download_models.py --embedding\n"
                f"当前 HF_HOME={hf_home or '未设置'}\n"
                f"原始错误: {e}"
            )

    def _load_model(self):
        """懒加载模型（类级别缓存）"""
        if LocalEmbeddingProvider._shared_model is None:
            try:
                from sentence_transformers import SentenceTransformer

                # 优先用本地缓存路径加载，避免联网
                model_path = self._resolve_local_path(self.model_name)
                logger.info(f"正在加载 embedding 模型: {self.model_name}"
                            f"{' (本地缓存)' if model_path != self.model_name else ''}")
                LocalEmbeddingProvider._shared_model = SentenceTransformer(model_path)
                # 获取模型维度
                test_embedding = LocalEmbeddingProvider._shared_model.encode("测试")
                LocalEmbeddingProvider._shared_dimension = len(test_embedding)
                logger.info(f"模型加载完成，维度: {LocalEmbeddingProvider._shared_dimension}")
            except ImportError:
                logger.error("未安装 sentence-transformers，请运行: pip install sentence-transformers")
                raise
            except Exception as e:
                logger.error(f"加载模型失败: {str(e)}")
                raise

    def get_embedding(self, text: str) -> List[float]:
        """
        获取文本的 embedding 向量

        Args:
            text: 输入文本

        Returns:
            embedding 向量列表
        """
        self._load_model()
        try:
            embedding = LocalEmbeddingProvider._shared_model.encode(text)
            return embedding.tolist()
        except Exception as e:
            logger.error(f"生成 embedding 失败: {str(e)}")
            raise

    def get_dimension(self) -> int:
        """
        获取 embedding 向量的维度

        Returns:
            向量维度
        """
        self._load_model()
        return LocalEmbeddingProvider._shared_dimension


class OpenAICompatibleEmbeddingProvider(EmbeddingProvider):
    """OpenAI 兼容的 API embedding 提供者（预留）"""

    def __init__(self, api_key: str, api_base: str = "https://api.deepseek.com/v1",
                 model: str = "deepseek-embed"):
        self.api_key = api_key
        self.api_base = api_base
        self.model = model
        self._dimension = None

    def get_embedding(self, text: str) -> List[float]:
        import requests
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        url = f"{self.api_base}/embeddings"
        data = {"model": self.model, "input": text}
        max_retries = 3
        delay = 1

        for attempt in range(max_retries):
            try:
                response = requests.post(url, headers=headers, json=data, timeout=30)
                response.raise_for_status()
                result = response.json()
                if "data" not in result or len(result["data"]) == 0:
                    raise ValueError("Embedding API 返回数据格式错误")
                embedding = result["data"][0]["embedding"]
                if self._dimension is None:
                    self._dimension = len(embedding)
                    logger.info(f"API embedding 维度: {self._dimension}")
                return embedding
            except Exception as e:
                if attempt == max_retries - 1:
                    logger.error(f"获取 embedding 失败，已达最大重试次数: {str(e)}")
                    raise
                logger.warning(f"API 调用失败，第 {attempt + 1} 次重试: {str(e)}")
                time.sleep(delay)

    def get_dimension(self) -> int:
        if self._dimension is None:
            test_embedding = self.get_embedding("测试")
            self._dimension = len(test_embedding)
        return self._dimension


def set_embedding_provider(provider: Optional[EmbeddingProvider] = None):
    global _current_provider
    if provider is None:
        provider = LocalEmbeddingProvider()
    _current_provider = provider
    logger.info(f"已设置 embedding 提供者: {provider.__class__.__name__}")


def get_embedding(text: str) -> List[float]:
    global _current_provider
    if _current_provider is None:
        set_embedding_provider(LocalEmbeddingProvider())
    return _current_provider.get_embedding(text)


def get_embedding_dimension() -> int:
    global _current_provider
    if _current_provider is None:
        set_embedding_provider(LocalEmbeddingProvider())
    return _current_provider.get_dimension()


def _init_default_provider():
    try:
        provider = LocalEmbeddingProvider()
        set_embedding_provider(provider)
    except Exception as e:
        logger.error(f"初始化默认 embedding 提供者失败: {str(e)}")
        raise


try:
    _init_default_provider()
except Exception:
    pass

if __name__ == "__main__":
    print("Testing embedding provider...")
    provider = LocalEmbeddingProvider()
    test_text = "这是一个测试句子"
    try:
        embedding = provider.get_embedding(test_text)
        print(f"Local provider test passed. Embedding dimension: {len(embedding)}")
        print(f"Embedding sample (first 5 values): {embedding[:5]}")
    except Exception as e:
        print(f"Local provider test failed: {str(e)}")

    try:
        global_embedding = get_embedding(test_text)
        print(f"Global get_embedding test passed. Dimension: {len(global_embedding)}")
    except Exception as e:
        print(f"Global get_embedding test failed: {str(e)}")