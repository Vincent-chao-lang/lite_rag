"""
RAG核心引擎

整合文档加载、向量化和检索
"""
import logging
from typing import List, Dict, Any, Optional
from pathlib import Path

from .document_loader import DocumentLoader, TextSplitter, Document
from .embeddings import create_embedding_model, EmbeddingModel
from .vector_store import create_vector_store, VectorStore, SearchResult

logger = logging.getLogger(__name__)


class RAGEngine:
    """
    RAG引擎

    功能:
    - 文档管理和索引
    - 向量检索
    - ACL感知检索
    """

    def __init__(
        self,
        embedding_model: EmbeddingModel,
        vector_store: VectorStore,
        chunk_size: int = 500,
        chunk_overlap: int = 50
    ):
        """
        初始化RAG引擎

        Args:
            embedding_model: 嵌入模型
            vector_store: 向量存储
            chunk_size: 文本块大小
            chunk_overlap: 文本块重叠大小
        """
        self.embedding_model = embedding_model
        self.vector_store = vector_store
        self.text_splitter = TextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )
        self.document_loader = DocumentLoader()

    async def add_documents(
        self,
        documents: List[Document],
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        添加文档到索引

        Args:
            documents: 文档列表
            metadata: 额外的元数据

        Returns:
            Dict: 添加结果统计
        """
        # 分割文档
        chunks = self.text_splitter.split_documents(documents)

        if not chunks:
            return {
                "success": True,
                "documents_added": 0,
                "chunks_indexed": 0
            }

        # 提取文本
        texts = [chunk["content"] for chunk in chunks]

        # 生成嵌入向量
        logger.info(f"Generating embeddings for {len(texts)} chunks...")
        embeddings = await self.embedding_model.embed(texts)

        # 准备元数据
        metadatas = [
            {**chunk["metadata"], **(metadata or {})}
            for chunk in chunks
        ]

        # 添加到向量存储
        logger.info(f"Adding {len(texts)} chunks to vector store...")
        ids = await self.vector_store.add(texts, embeddings, metadatas)

        logger.info(f"Successfully indexed {len(ids)} chunks")

        return {
            "success": True,
            "documents_added": len(documents),
            "chunks_indexed": len(ids),
            "ids": ids
        }

    async def add_file(
        self,
        file_path: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        从文件添加文档

        Args:
            file_path: 文件路径
            metadata: 额外的元数据

        Returns:
            Dict: 添加结果
        """
        # 加载文档
        document = await self.document_loader.load(file_path, metadata)

        # 添加到索引
        return await self.add_documents([document])

    async def add_directory(
        self,
        directory: str,
        pattern: str = "*",
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        从目录添加所有文档

        Args:
            directory: 目录路径
            pattern: 文件匹配模式
            metadata: 额外的元数据

        Returns:
            Dict: 添加结果
        """
        # 加载目录中的文档
        documents = await self.document_loader.load_directory(
            directory,
            pattern,
            metadata
        )

        if not documents:
            return {
                "success": True,
                "documents_added": 0,
                "chunks_indexed": 0
            }

        # 添加到索引
        return await self.add_documents(documents, metadata)

    async def add_text(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        添加文本

        Args:
            text: 文本内容
            metadata: 元数据

        Returns:
            Dict: 添加结果
        """
        document = Document(
            content=text,
            metadata=metadata or {}
        )

        return await self.add_documents([document])

    async def search(
        self,
        query: str,
        top_k: int = 5,
        min_score: float = 0.0,
        filter: Optional[Dict[str, Any]] = None
    ) -> List[SearchResult]:
        """
        向量搜索

        Args:
            query: 查询文本
            top_k: 返回结果数量
            min_score: 最小相似度分数
            filter: 元数据过滤条件

        Returns:
            List[SearchResult]: 搜索结果列表
        """
        # 生成查询向量
        query_embedding = await self.embedding_model.embed(query)
        query_embedding = query_embedding[0]

        # 搜索
        results = await self.vector_store.search(
            query_embedding=query_embedding,
            top_k=top_k,
            filter=filter
        )

        # 过滤低分结果
        if min_score > 0:
            results = [r for r in results if r.score >= min_score]

        return results

    async def search_with_acl(
        self,
        query: str,
        acl_filter: Dict[str, Any],
        top_k: int = 5,
        min_score: float = 0.0
    ) -> List[SearchResult]:
        """
        ACL感知搜索

        Args:
            query: 查询文本
            acl_filter: ACL过滤条件
                - user_id: 用户ID
                - department: 部门
                - app_id: 应用ID
                - data_classification: 数据级别
            top_k: 返回结果数量
            min_score: 最小相似度分数

        Returns:
            List[SearchResult]: 搜索结果列表
        """
        import re

        # 构建过滤条件
        filter_conditions = {}

        # 用户级别的ACL
        if acl_filter.get("user_id"):
            filter_conditions["user_id"] = acl_filter["user_id"]

        # 部门级别的ACL
        if acl_filter.get("department"):
            # 匹配文档的department字段
            filter_conditions["department"] = acl_filter["department"]

        # 数据级别ACL
        data_level = acl_filter.get("data_classification", "public")

        # 构建数据级别过滤
        # 允许访问: public, internal(同部门), restricted(拥有者)
        allowed_levels = ["public"]

        if data_level == "internal":
            allowed_levels.extend(["internal"])

        if data_level == "restricted":
            allowed_levels.extend(["internal", "restricted"])

        # 数据级别过滤会在查询后处理
        filter_conditions["data_classification"] = allowed_levels

        # 执行搜索
        results = await self.search(
            query=query,
            top_k=top_k * 2,  # 获取更多结果以便ACL过滤
            min_score=min_score
        )

        # 应用ACL过滤
        filtered_results = []

        for result in results:
            metadata = result.metadata

            # 检查数据级别
            doc_level = metadata.get("data_classification", "public")

            # public级别所有人可访问
            if doc_level == "public":
                filtered_results.append(result)

            # internal级别需要同部门
            elif doc_level == "internal":
                if acl_filter.get("department") == metadata.get("department"):
                    filtered_results.append(result)

            # restricted级别需要是拥有者或同部门
            elif doc_level == "restricted":
                if (acl_filter.get("user_id") == metadata.get("owner_id") or
                    acl_filter.get("department") == metadata.get("department")):
                    filtered_results.append(result)

            # secret级别只拥有者可访问
            elif doc_level == "secret":
                if acl_filter.get("user_id") == metadata.get("owner_id"):
                    filtered_results.append(result)

        # 返回前top_k个结果
        return filtered_results[:top_k]

    async def delete_by_filter(self, filter: Dict[str, Any]):
        """
        根据过滤条件删除文档

        Args:
            filter: 过滤条件
        """
        # 如果是ChromaDB，可以直接通过where条件删除
        if hasattr(self.vector_store, 'get_by_filter'):
            documents = self.vector_store.get_by_filter(filter)
            ids = [doc['id'] for doc in documents]
            await self.vector_store.delete(ids)
        else:
            logger.warning("Delete by filter not supported by this vector store")

    async def clear(self):
        """清空所有文档"""
        await self.vector_store.clear()
        logger.info("Cleared all documents from vector store")

    @property
    def stats(self) -> Dict[str, Any]:
        """
        获取引擎统计信息

        Returns:
            Dict: 统计信息
        """
        return {
            "total_documents": self.vector_store.count,
            "embedding_dimension": self.embedding_model.dimension,
            "chunk_size": self.text_splitter.chunk_size,
            "chunk_overlap": self.text_splitter.chunk_overlap
        }


def create_rag_engine(
    embedding_model_type: str = "sentence_transformer",
    vector_store_type: str = "chroma",
    **kwargs
) -> RAGEngine:
    """
    创建RAG引擎

    Args:
        embedding_model_type: 嵌入模型类型
        vector_store_type: 向量存储类型
        **kwargs: 其他参数

    Returns:
        RAGEngine: RAG引擎实例
    """
    # 创建嵌入模型
    embedding_model = create_embedding_model(
        model_type=embedding_model_type,
        **{k: v for k, v in kwargs.items() if k.startswith("embedding_")}
    )

    # 创建向量存储
    vector_store = create_vector_store(
        store_type=vector_store_type,
        **{k: v for k, v in kwargs.items() if k.startswith("store_")}
    )

    # 创建RAG引擎
    return RAGEngine(
        embedding_model=embedding_model,
        vector_store=vector_store,
        chunk_size=kwargs.get("chunk_size", 500),
        chunk_overlap=kwargs.get("chunk_overlap", 50)
    )
