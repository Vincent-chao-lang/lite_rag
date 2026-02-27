"""
向量化模块

使用轻量级嵌入模型生成向量
"""
import logging
from typing import List, Union, Optional
import numpy as np

logger = logging.getLogger(__name__)


class EmbeddingModel:
    """
    嵌入模型基类
    """

    async def embed(self, texts: Union[str, List[str]]) -> List[List[float]]:
        """
        生成嵌入向量

        Args:
            texts: 输入文本或文本列表

        Returns:
            List[List[float]]: 嵌入向量列表
        """
        raise NotImplementedError

    @property
    def dimension(self) -> int:
        """返回向量维度"""
        raise NotImplementedError


class SentenceTransformerEmbedding(EmbeddingModel):
    """
    Sentence Transformer嵌入模型

    使用轻量级的开源模型
    """

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        device: str = "cpu"
    ):
        """
        初始化模型

        Args:
            model_name: 模型名称
            device: 运行设备 (cpu, cuda, mps)
        """
        self.model_name = model_name
        self.device = device
        self._model = None
        self._dimension = 384  # all-MiniLM-L6-v2 的维度

    @property
    def model(self):
        """懒加载模型"""
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                logger.info(f"Loading embedding model: {self.model_name}")
                self._model = SentenceTransformer(self.model_name, device=self.device)
                logger.info(f"Model loaded, dimension: {self._dimension}")
            except ImportError:
                logger.error("sentence-transformers not installed")
                raise
        return self._model

    async def embed(self, texts: Union[str, List[str]]) -> List[List[float]]:
        """
        生成嵌入向量

        Args:
            texts: 输入文本或文本列表

        Returns:
            List[List[float]]: 嵌入向量列表
        """
        # 统一转换为列表
        if isinstance(texts, str):
            texts = [texts]

        # 生成嵌入
        embeddings = self.model.encode(
            texts,
            convert_to_numpy=True,
            show_progress_bar=False,
            normalize_embeddings=True  # L2归一化
        )

        # 转换为列表
        return embeddings.tolist()

    @property
    def dimension(self) -> int:
        """返回向量维度"""
        return self._dimension


class APIEmbedding(EmbeddingModel):
    """
    API嵌入模型

    通过API调用获取嵌入向量
    """

    def __init__(
        self,
        api_url: str,
        api_key: str,
        dimension: int = 1536,
        model: str = "text-embedding-ada-002"
    ):
        """
        初始化API嵌入

        Args:
            api_url: API地址
            api_key: API密钥
            dimension: 向量维度
            model: 模型名称
        """
        self.api_url = api_url
        self.api_key = api_key
        self._dimension = dimension
        self.model = model

    async def embed(self, texts: Union[str, List[str]]) -> List[List[float]]:
        """
        通过API生成嵌入向量

        Args:
            texts: 输入文本或文本列表

        Returns:
            List[List[float]]: 嵌入向量列表
        """
        import httpx

        if isinstance(texts, str):
            texts = [texts]

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        data = {
            "input": texts,
            "model": self.model
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                self.api_url,
                headers=headers,
                json=data
            )
            response.raise_for_status()
            result = response.json()

        # 提取嵌入向量
        embeddings = [item["embedding"] for item in result["data"]]
        return embeddings

    @property
    def dimension(self) -> int:
        """返回向量维度"""
        return self._dimension


class EmbeddingCache:
    """
    嵌入缓存

    缓存已生成的嵌入向量，避免重复计算
    """

    def __init__(self, max_size: int = 10000):
        """
        初始化缓存

        Args:
            max_size: 最大缓存条目数
        """
        self.max_size = max_size
        self._cache: dict = {}

    def _get_key(self, text: str) -> str:
        """生成缓存键"""
        import hashlib
        return hashlib.md5(text.encode()).hexdigest()

    def get(self, text: str) -> Optional[List[float]]:
        """获取缓存的嵌入"""
        key = self._get_key(text)
        return self._cache.get(key)

    def set(self, text: str, embedding: List[float]):
        """设置缓存"""
        # 如果缓存满了，删除最旧的条目
        if len(self._cache) >= self.max_size:
            # 简单的FIFO删除
            oldest_key = next(iter(self._cache))
            del self._cache[oldest_key]

        key = self._get_key(text)
        self._cache[key] = embedding

    def clear(self):
        """清空缓存"""
        self._cache.clear()


class CachedEmbeddingModel(EmbeddingModel):
    """
    带缓存的嵌入模型包装器
    """

    def __init__(
        self,
        base_model: EmbeddingModel,
        cache_size: int = 10000
    ):
        """
        初始化

        Args:
            base_model: 基础嵌入模型
            cache_size: 缓存大小
        """
        self.base_model = base_model
        self.cache = EmbeddingCache(max_size=cache_size)

    async def embed(self, texts: Union[str, List[str]]) -> List[List[float]]:
        """
        生成嵌入向量（带缓存）

        Args:
            texts: 输入文本或文本列表

        Returns:
            List[List[float]]: 嵌入向量列表
        """
        if isinstance(texts, str):
            texts = [texts]

        embeddings = []
        uncached_texts = []
        uncached_indices = []

        # 首先检查缓存
        for i, text in enumerate(texts):
            cached = self.cache.get(text)
            if cached is not None:
                embeddings.append((i, cached))
            else:
                uncached_texts.append(text)
                uncached_indices.append(i)

        # 生成未缓存的嵌入
        if uncached_texts:
            new_embeddings = await self.base_model.embed(uncached_texts)

            # 更新缓存
            for text, emb in zip(uncached_texts, new_embeddings):
                self.cache.set(text, emb)

            # 添加到结果
            for idx, emb in zip(uncached_indices, new_embeddings):
                embeddings.append((idx, emb))

        # 按原始顺序排序
        embeddings.sort(key=lambda x: x[0])
        return [emb for _, emb in embeddings]

    @property
    def dimension(self) -> int:
        """返回向量维度"""
        return self.base_model.dimension


def create_embedding_model(
    model_type: str = "sentence_transformer",
    **kwargs
) -> EmbeddingModel:
    """
    创建嵌入模型

    Args:
        model_type: 模型类型
            - "sentence_transformer": Sentence Transformer
            - "api": API调用
        **kwargs: 模型参数

    Returns:
        EmbeddingModel: 嵌入模型实例
    """
    if model_type == "sentence_transformer":
        model = SentenceTransformerEmbedding(
            model_name=kwargs.get("model_name", "sentence-transformers/all-MiniLM-L6-v2"),
            device=kwargs.get("device", "cpu")
        )
    elif model_type == "api":
        model = APIEmbedding(
            api_url=kwargs.get("api_url"),
            api_key=kwargs.get("api_key"),
            dimension=kwargs.get("dimension", 1536),
            model=kwargs.get("model", "text-embedding-ada-002")
        )
    else:
        raise ValueError(f"Unknown model type: {model_type}")

    # 添加缓存
    cache_size = kwargs.get("cache_size", 10000)
    if cache_size > 0:
        model = CachedEmbeddingModel(model, cache_size)

    return model
