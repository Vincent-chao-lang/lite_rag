"""
RAG API路由

提供文档管理和检索接口
"""
from fastapi import APIRouter, UploadFile, File, HTTPException, Form
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import logging
import aiofiles
import os

from ..core.rag_engine import create_rag_engine

logger = logging.getLogger(__name__)

router = APIRouter()

# 全局RAG引擎实例
_rag_engine = None


def get_rag_engine():
    """获取RAG引擎实例"""
    global _rag_engine
    if _rag_engine is None:
        raise HTTPException(status_code=503, detail="RAG engine not initialized")
    return _rag_engine


# ==================== 请求/响应模型 ====================


class AddTextRequest(BaseModel):
    """添加文本请求"""
    text: str = Field(..., description="文本内容")
    metadata: Optional[Dict[str, Any]] = Field(None, description="元数据")


class SearchRequest(BaseModel):
    """搜索请求"""
    query: str = Field(..., description="查询文本")
    top_k: int = Field(5, ge=1, le=20, description="返回结果数量")
    min_score: float = Field(0.0, ge=0.0, le=1.0, description="最小相似度分数")
    filter: Optional[Dict[str, Any]] = Field(None, description="元数据过滤条件")


class ACLSearchRequest(BaseModel):
    """ACL搜索请求"""
    query: str = Field(..., description="查询文本")
    user_id: str = Field(..., description="用户ID")
    department: str = Field(..., description="部门")
    app_id: str = Field(..., description="应用ID")
    data_classification: str = Field("public", description="数据级别")
    top_k: int = Field(5, ge=1, le=20, description="返回结果数量")
    min_score: float = Field(0.0, ge=0.0, le=1.0, description="最小相似度分数")


class DocumentInfo(BaseModel):
    """文档信息"""
    chunk_id: str
    content: str
    metadata: Dict[str, Any]
    score: float


class SearchResponse(BaseModel):
    """搜索响应"""
    query: str
    results: List[DocumentInfo]
    total_found: int


class StatsResponse(BaseModel):
    """统计信息响应"""
    total_documents: int
    embedding_dimension: int
    chunk_size: int
    chunk_overlap: int


# ==================== API端点 ====================


@router.post("/documents/text", response_model=Dict[str, Any])
async def add_text(request: AddTextRequest):
    """
    添加文本到索引

    Args:
        request: 添加文本请求

    Returns:
        Dict: 添加结果
    """
    engine = get_rag_engine()

    result = await engine.add_text(
        text=request.text,
        metadata=request.metadata
    )

    return result


@router.post("/documents/file")
async def add_file(
    file: UploadFile = File(...),
    metadata: str = Form(None)
):
    """
    上传文件到索引

    Args:
        file: 上传的文件
        metadata: 元数据JSON字符串

    Returns:
        Dict: 添加结果
    """
    import json

    engine = get_rag_engine()

    # 解析元数据
    meta_dict = {}
    if metadata:
        try:
            meta_dict = json.loads(metadata)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid metadata JSON")

    # 保存临时文件
    temp_path = f"/tmp/{file.filename}"
    async with aiofiles.open(temp_path, 'wb') as f:
        content = await file.read()
        await f.write(content)

    try:
        # 添加文件
        result = await engine.add_file(
            file_path=temp_path,
            metadata=meta_dict
        )

        # 添加文件名到元数据
        result["filename"] = file.filename

        return result

    finally:
        # 删除临时文件
        if os.path.exists(temp_path):
            os.remove(temp_path)


@router.post("/documents/search", response_model=SearchResponse)
async def search(request: SearchRequest):
    """
    向量搜索

    Args:
        request: 搜索请求

    Returns:
        SearchResponse: 搜索结果
    """
    engine = get_rag_engine()

    results = await engine.search(
        query=request.query,
        top_k=request.top_k,
        min_score=request.min_score,
        filter=request.filter
    )

    # 转换为响应格式
    documents = [
        DocumentInfo(
            chunk_id=r.chunk_id,
            content=r.content,
            metadata=r.metadata,
            score=round(r.score, 4)
        )
        for r in results
    ]

    return SearchResponse(
        query=request.query,
        results=documents,
        total_found=len(documents)
    )


@router.post("/documents/search/acl", response_model=SearchResponse)
async def search_with_acl(request: ACLSearchRequest):
    """
    ACL感知搜索

    Args:
        request: ACL搜索请求

    Returns:
        SearchResponse: 搜索结果
    """
    engine = get_rag_engine()

    acl_filter = {
        "user_id": request.user_id,
        "department": request.department,
        "app_id": request.app_id,
        "data_classification": request.data_classification
    }

    results = await engine.search_with_acl(
        query=request.query,
        acl_filter=acl_filter,
        top_k=request.top_k,
        min_score=request.min_score
    )

    # 转换为响应格式
    documents = [
        DocumentInfo(
            chunk_id=r.chunk_id,
            content=r.content,
            metadata=r.metadata,
            score=round(r.score, 4)
        )
        for r in results
    ]

    return SearchResponse(
        query=request.query,
        results=documents,
        total_found=len(documents)
    )


@router.get("/documents/stats", response_model=StatsResponse)
async def get_stats():
    """
    获取统计信息

    Returns:
        StatsResponse: 统计信息
    """
    engine = get_rag_engine()
    stats = engine.stats

    return StatsResponse(**stats)


@router.delete("/documents")
async def clear_documents():
    """
    清空所有文档

    Returns:
        Dict: 操作结果
    """
    engine = get_rag_engine()
    await engine.clear()

    return {"success": True, "message": "All documents cleared"}


@router.get("/health")
async def health_check():
    """
    健康检查

    Returns:
        Dict: 健康状态
    """
    try:
        engine = get_rag_engine()
        stats = engine.stats

        return {
            "status": "healthy",
            "stats": stats
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e)
        }


# Gateway兼容端点
# 这些端点与Gateway的RAG客户端接口兼容


@router.post("/retrieve")
async def gateway_retrieve(request: Dict[str, Any]):
    """
    Gateway兼容的检索接口

    与Gateway的rag.client.retrieve接口兼容

    Args:
        request: 检索请求
            - query: 查询文本
            - top_k: 返回数量 (默认5)
            - user: ACL用户信息
            - collection: 集合名称 (可选)

    Returns:
        Dict: 检索结果
    """
    engine = get_rag_engine()

    query = request.get("query", "")
    top_k = request.get("top_k", 5)
    user_info = request.get("user", {})

    # 如果有ACL信息，使用ACL搜索
    if user_info:
        results = await engine.search_with_acl(
            query=query,
            acl_filter=user_info,
            top_k=top_k
        )
    else:
        results = await engine.search(
            query=query,
            top_k=top_k
        )

    # 转换为Gateway格式
    passages = [
        {
            "content": r.content,
            "metadata": r.metadata,
            "score": r.score
        }
        for r in results
    ]

    return {
        "passages": passages,
        "total": len(passages)
    }


@router.post("/query")
async def gateway_query(request: Dict[str, Any]):
    """
    Gateway兼容的查询接口

    支持RAG增强的查询

    Args:
        request: 查询请求
            - query: 查询文本
            - top_k: 返回数量 (默认5)
            - user: ACL用户信息 (可选)

    Returns:
        Dict: 查询结果 (包含检索的上下文)
    """
    engine = get_rag_engine()

    query = request.get("query", "")
    top_k = request.get("top_k", 5)
    user_info = request.get("user", {})

    # 执行检索
    if user_info:
        results = await engine.search_with_acl(
            query=query,
            acl_filter=user_info,
            top_k=top_k
        )
    else:
        results = await engine.search(
            query=query,
            top_k=top_k
        )

    # 构建上下文
    context = "\n\n".join([
        f"[来源: {r.metadata.get('source', 'unknown')}]\n{r.content}"
        for r in results
    ])

    # 转换为Gateway格式
    passages = [
        {
            "content": r.content,
            "metadata": r.metadata,
            "score": r.score
        }
        for r in results
    ]

    return {
        "query": query,
        "context": context,
        "passages": passages,
        "total": len(passages)
    }
