"""
Lite RAG - 轻量级RAG服务主应用
"""
import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from uvicorn import Config, Server
import asyncio

from app.api.routes import router, _rag_engine
from app.core.rag_engine import create_rag_engine

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动
    logger.info("Starting Lite RAG service...")

    # 初始化RAG引擎
    global _rag_engine

    # 从环境变量读取配置
    embedding_type = os.getenv("EMBEDDING_TYPE", "sentence_transformer")
    store_type = os.getenv("VECTOR_STORE", "chroma")

    # 构建配置
    config = {
        "chunk_size": int(os.getenv("CHUNK_SIZE", "500")),
        "chunk_overlap": int(os.getenv("CHUNK_OVERLAP", "50")),
    }

    # 嵌入模型配置
    if embedding_type == "sentence_transformer":
        config.update({
            "embedding_model_name": os.getenv(
                "EMBEDDING_MODEL",
                "sentence-transformers/all-MiniLM-L6-v2"
            ),
            "embedding_device": os.getenv("EMBEDDING_DEVICE", "cpu"),
            "embedding_cache_size": int(os.getenv("EMBEDDING_CACHE", "10000")),
        })
    elif embedding_type == "api":
        config.update({
            "embedding_api_url": os.getenv("EMBEDDING_API_URL"),
            "embedding_api_key": os.getenv("EMBEDDING_API_KEY"),
            "embedding_dimension": int(os.getenv("EMBEDDING_DIM", "1536")),
        })

    # 向量存储配置
    if store_type == "chroma":
        config.update({
            "store_persist_directory": os.getenv("CHROMA_PERSIST_DIR", "./data/chroma"),
            "store_collection_name": os.getenv("CHROMA_COLLECTION", "documents"),
            "store_embedding_dimension": int(os.getenv("EMBEDDING_DIM", "384")),
        })
    elif store_type == "memory":
        config.update({
            "store_embedding_dimension": int(os.getenv("EMBEDDING_DIM", "384")),
        })

    try:
        logger.info(f"Initializing RAG engine with {embedding_type} embeddings and {store_type} vector store...")
        _rag_engine = create_rag_engine(
            embedding_model_type=embedding_type,
            vector_store_type=store_type,
            **config
        )

        stats = _rag_engine.stats
        logger.info(f"RAG engine initialized. Current documents: {stats['total_documents']}")
        logger.info(f"Embedding dimension: {stats['embedding_dimension']}")

    except Exception as e:
        logger.error(f"Failed to initialize RAG engine: {e}")
        raise

    yield

    # 关闭
    logger.info("Shutting down Lite RAG service...")


# 创建FastAPI应用
app = FastAPI(
    title="Lite RAG Service",
    description="轻量级RAG检索服务，与AI Gateway集成",
    version="1.0.0",
    lifespan=lifespan
)

# 添加CORS支持
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(router, prefix="/api/v1")


@app.get("/")
async def root():
    """根路径"""
    return {
        "service": "Lite RAG",
        "version": "1.0.0",
        "status": "running"
    }


def main():
    """主函数"""
    import uvicorn

    port = int(os.getenv("PORT", "8020"))
    host = os.getenv("HOST", "0.0.0.0")

    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=os.getenv("RELOAD", "false").lower() == "true",
        log_level="info"
    )


if __name__ == "__main__":
    main()
