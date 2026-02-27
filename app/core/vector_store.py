"""
向量存储模块

使用ChromaDB作为向量数据库
"""
import logging
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
import uuid

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    """搜索结果"""
    content: str
    metadata: Dict[str, Any]
    score: float
    chunk_id: str


class VectorStore:
    """
    向量存储基类
    """

    async def add(
        self,
        texts: List[str],
        embeddings: List[List[float]],
        metadatas: List[Dict[str, Any]]
    ) -> List[str]:
        """
        添加文档

        Args:
            texts: 文本列表
            embeddings: 嵌入向量列表
            metadatas: 元数据列表

        Returns:
            List[str]: 文档ID列表
        """
        raise NotImplementedError

    async def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filter: Optional[Dict[str, Any]] = None
    ) -> List[SearchResult]:
        """
        向量搜索

        Args:
            query_embedding: 查询向量
            top_k: 返回结果数量
            filter: 元数据过滤条件

        Returns:
            List[SearchResult]: 搜索结果列表
        """
        raise NotImplementedError

    async def delete(self, ids: List[str]):
        """
        删除文档

        Args:
            ids: 文档ID列表
        """
        raise NotImplementedError

    async def clear(self):
        """清空所有文档"""
        raise NotImplementedError

    @property
    def count(self) -> int:
        """文档总数"""
        raise NotImplementedError


class ChromaVectorStore(VectorStore):
    """
    ChromaDB向量存储
    """

    def __init__(
        self,
        collection_name: str = "documents",
        persist_directory: Optional[str] = None,
        embedding_dimension: int = 384
    ):
        """
        初始化ChromaDB存储

        Args:
            collection_name: 集合名称
            persist_directory: 持久化目录
            embedding_dimension: 嵌入向量维度
        """
        self.collection_name = collection_name
        self.persist_directory = persist_directory
        self.embedding_dimension = embedding_dimension
        self._client = None
        self._collection = None

    @property
    def client(self):
        """懒加载ChromaDB客户端"""
        if self._client is None:
            try:
                import chromadb
                if self.persist_directory:
                    self._client = chromadb.PersistentClient(path=self.persist_directory)
                else:
                    self._client = chromadb.Client()
                logger.info(f"ChromaDB client initialized: {self.persist_directory or 'in-memory'}")
            except ImportError:
                logger.error("chromadb not installed")
                raise
        return self._client

    @property
    def collection(self):
        """获取或创建集合"""
        if self._collection is None:
            try:
                # 尝试获取现有集合
                self._collection = self.client.get_collection(
                    name=self.collection_name
                )
                logger.info(f"Loaded existing collection: {self.collection_name}")
            except Exception:
                # 创建新集合
                self._collection = self.client.create_collection(
                    name=self.collection_name,
                    metadata={"hnsw:space": "cosine"}
                )
                logger.info(f"Created new collection: {self.collection_name}")
        return self._collection

    async def add(
        self,
        texts: List[str],
        embeddings: List[List[float]],
        metadatas: List[Dict[str, Any]]
    ) -> List[str]:
        """
        添加文档

        Args:
            texts: 文本列表
            embeddings: 嵌入向量列表
            metadatas: 元数据列表

        Returns:
            List[str]: 文档ID列表
        """
        if not (len(texts) == len(embeddings) == len(metadatas)):
            raise ValueError("texts, embeddings, and metadatas must have the same length")

        # 生成ID
        ids = [str(uuid.uuid4()) for _ in texts]

        # 添加到ChromaDB
        self.collection.add(
            documents=texts,
            embeddings=embeddings,
            metadatas=metadatas,
            ids=ids
        )

        logger.info(f"Added {len(ids)} documents to collection")
        return ids

    async def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filter: Optional[Dict[str, Any]] = None
    ) -> List[SearchResult]:
        """
        向量搜索

        Args:
            query_embedding: 查询向量
            top_k: 返回结果数量
            filter: 元数据过滤条件

        Returns:
            List[SearchResult]: 搜索结果列表
        """
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=filter
        )

        search_results = []

        if results['documents'] and results['documents'][0]:
            for i, doc in enumerate(results['documents'][0]):
                metadata = results['metadatas'][0][i] if results['metadatas'] else {}
                distance = results['distances'][0][i] if results['distances'] else 0

                # 转换距离为相似度分数 (cosine distance -> similarity)
                score = 1 - distance

                search_results.append(SearchResult(
                    content=doc,
                    metadata=metadata,
                    score=score,
                    chunk_id=metadata.get('chunk_id', '')
                ))

        return search_results

    async def delete(self, ids: List[str]):
        """
        删除文档

        Args:
            ids: 文档ID列表
        """
        self.collection.delete(ids=ids)
        logger.info(f"Deleted {len(ids)} documents")

    async def clear(self):
        """清空所有文档"""
        try:
            self.client.delete_collection(name=self.collection_name)
            self._collection = None
            logger.info(f"Cleared collection: {self.collection_name}")
        except Exception as e:
            logger.error(f"Failed to clear collection: {e}")

    @property
    def count(self) -> int:
        """文档总数"""
        return self.collection.count()

    def get_by_filter(
        self,
        filter: Dict[str, Any],
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        根据元数据过滤获取文档

        Args:
            filter: 过滤条件
            limit: 最大返回数量

        Returns:
            List[Dict]: 文档列表
        """
        results = self.collection.get(
            where=filter,
            limit=limit
        )

        documents = []
        if results['documents']:
            for i, doc in enumerate(results['documents']):
                documents.append({
                    'content': doc,
                    'metadata': results['metadatas'][i] if results['metadatas'] else {},
                    'id': results['ids'][i] if results['ids'] else ''
                })

        return documents


class InMemoryVectorStore(VectorStore):
    """
    内存向量存储

    用于开发测试
    """

    def __init__(self, embedding_dimension: int = 384):
        """
        初始化内存存储

        Args:
            embedding_dimension: 嵌入向量维度
        """
        self.embedding_dimension = embedding_dimension
        self._documents: Dict[str, Dict[str, Any]] = {}

    async def add(
        self,
        texts: List[str],
        embeddings: List[List[float]],
        metadatas: List[Dict[str, Any]]
    ) -> List[str]:
        """添加文档"""
        ids = []
        for text, emb, meta in zip(texts, embeddings, metadatas):
            doc_id = str(uuid.uuid4())
            self._documents[doc_id] = {
                'content': text,
                'embedding': emb,
                'metadata': meta
            }
            ids.append(doc_id)

        logger.info(f"Added {len(ids)} documents to in-memory store")
        return ids

    async def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filter: Optional[Dict[str, Any]] = None
    ) -> List[SearchResult]:
        """
        向量搜索

        使用简单的余弦相似度
        """
        import numpy as np

        results = []

        for doc_id, doc in self._documents.items():
            # 应用过滤条件
            if filter:
                match = True
                for key, value in filter.items():
                    if doc['metadata'].get(key) != value:
                        match = False
                        break
                if not match:
                    continue

            # 计算余弦相似度
            doc_emb = np.array(doc['embedding'])
            query_emb = np.array(query_embedding)

            similarity = np.dot(doc_emb, query_emb) / (
                np.linalg.norm(doc_emb) * np.linalg.norm(query_emb)
            )

            results.append(SearchResult(
                content=doc['content'],
                metadata=doc['metadata'],
                score=float(similarity),
                chunk_id=doc['metadata'].get('chunk_id', '')
            ))

        # 按分数排序
        results.sort(key=lambda x: x.score, reverse=True)
        return results[:top_k]

    async def delete(self, ids: List[str]):
        """删除文档"""
        for doc_id in ids:
            self._documents.pop(doc_id, None)
        logger.info(f"Deleted {len(ids)} documents")

    async def clear(self):
        """清空所有文档"""
        self._documents.clear()
        logger.info("Cleared all documents")

    @property
    def count(self) -> int:
        """文档总数"""
        return len(self._documents)


def create_vector_store(
    store_type: str = "chroma",
    **kwargs
) -> VectorStore:
    """
    创建向量存储

    Args:
        store_type: 存储类型
            - "chroma": ChromaDB
            - "memory": 内存存储
        **kwargs: 存储参数

    Returns:
        VectorStore: 向量存储实例
    """
    if store_type == "chroma":
        return ChromaVectorStore(
            collection_name=kwargs.get("collection_name", "documents"),
            persist_directory=kwargs.get("persist_directory", "./chroma_db"),
            embedding_dimension=kwargs.get("embedding_dimension", 384)
        )
    elif store_type == "memory":
        return InMemoryVectorStore(
            embedding_dimension=kwargs.get("embedding_dimension", 384)
        )
    else:
        raise ValueError(f"Unknown store type: {store_type}")
