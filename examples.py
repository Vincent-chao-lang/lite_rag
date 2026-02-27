"""
Lite RAG 使用示例

演示如何使用Lite RAG服务的各种功能
"""
import asyncio
import httpx
import json
from pathlib import Path


class LiteRAGClient:
    """Lite RAG客户端"""

    def __init__(self, base_url: str = "http://localhost:8020"):
        self.base_url = base_url

    async def add_text(self, text: str, metadata: dict = None) -> dict:
        """添加文本"""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/api/v1/documents/text",
                json={"text": text, "metadata": metadata or {}}
            )
            response.raise_for_status()
            return response.json()

    async def search(self, query: str, top_k: int = 5) -> dict:
        """搜索文档"""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/api/v1/documents/search",
                json={"query": query, "top_k": top_k}
            )
            response.raise_for_status()
            return response.json()

    async def search_with_acl(
        self,
        query: str,
        user_id: str,
        department: str,
        data_classification: str = "public",
        top_k: int = 5
    ) -> dict:
        """ACL感知搜索"""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/api/v1/documents/search/acl",
                json={
                    "query": query,
                    "user_id": user_id,
                    "department": department,
                    "data_classification": data_classification,
                    "top_k": top_k
                }
            )
            response.raise_for_status()
            return response.json()

    async def get_stats(self) -> dict:
        """获取统计信息"""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}/api/v1/documents/stats"
            )
            response.raise_for_status()
            return response.json()


async def example_basic_usage():
    """基础使用示例"""
    print("=== 基础使用示例 ===\n")

    client = LiteRAGClient()

    # 1. 添加一些示例文档
    print("1. 添加示例文档...")

    documents = [
        {
            "text": "AI Gateway是一个企业级AI服务网关，提供统一的模型接入、权限控制和RAG集成。",
            "metadata": {"title": "AI Gateway介绍", "category": "产品"}
        },
        {
            "text": "Lite RAG是轻量级的检索增强生成服务，支持多种文档格式和ACL权限控制。",
            "metadata": {"title": "Lite RAG介绍", "category": "产品"}
        },
        {
            "text": "RAG技术结合了检索和生成，可以提供更准确、更有依据的回答。",
            "metadata": {"title": "RAG技术", "category": "技术"}
        },
        {
            "text": "向量数据库使用嵌入向量来存储和检索文档，ChromaDB是一个轻量级的选择。",
            "metadata": {"title": "向量数据库", "category": "技术"}
        },
        {
            "text": "Sentence Transformer是一种轻量级的嵌入模型，可以在CPU上高效运行。",
            "metadata": {"title": "嵌入模型", "category": "技术"}
        }
    ]

    for doc in documents:
        result = await client.add_text(doc["text"], doc["metadata"])
        print(f"   添加: {doc['title']} -> {result['chunks_indexed']} 个块")

    print()

    # 2. 等待索引完成
    await asyncio.sleep(2)

    # 3. 执行搜索
    print("2. 执行搜索...")

    queries = [
        "什么是AI Gateway？",
        "RAG是如何工作的？",
        "如何选择向量数据库？"
    ]

    for query in queries:
        print(f"\n查询: {query}")
        results = await client.search(query, top_k=3)

        print(f"找到 {results['total_found']} 个结果:")
        for i, result in enumerate(results['results'], 1):
            print(f"  {i}. [{result['score']:.4f}] {result['content'][:80]}...")

    print()


async def example_acl_search():
    """ACL搜索示例"""
    print("=== ACL权限搜索示例 ===\n")

    client = LiteRAGClient()

    # 添加不同权限级别的文档
    print("1. 添加不同权限级别的文档...")

    acl_documents = [
        {
            "text": "这是一份公开的产品介绍文档，所有人都可以访问。",
            "metadata": {
                "title": "公开产品介绍",
                "data_classification": "public",
                "department": "市场部"
            }
        },
        {
            "text": "这是技术部的内部文档，包含技术实现细节。",
            "metadata": {
                "title": "技术实现文档",
                "data_classification": "internal",
                "department": "技术部"
            }
        },
        {
            "text": "这是财务部的内部文档，包含财务流程说明。",
            "metadata": {
                "title": "财务流程文档",
                "data_classification": "internal",
                "department": "财务部"
            }
        },
        {
            "text": "这是受限制的客户数据，只有特定人员可以访问。",
            "metadata": {
                "title": "客户数据",
                "data_classification": "restricted",
                "department": "销售部",
                "owner_id": "user_001"
            }
        }
    ]

    for doc in acl_documents:
        result = await client.add_text(doc["text"], doc["metadata"])
        print(f"   添加: {doc['title']} ({doc['metadata']['data_classification']})")

    print()
    await asyncio.sleep(2)

    # 2. 不同用户搜索
    print("2. 不同用户执行搜索...")

    scenarios = [
        {
            "user": "张三 (技术部)",
            "params": {"user_id": "zhangsan", "department": "技术部", "data_classification": "internal"}
        },
        {
            "user": "李四 (财务部)",
            "params": {"user_id": "lisi", "department": "财务部", "data_classification": "internal"}
        },
        {
            "user": "王五 (user_001)",
            "params": {"user_id": "user_001", "department": "销售部", "data_classification": "restricted"}
        }
    ]

    query = "文档"

    for scenario in scenarios:
        print(f"\n{scenario['user']} 搜索: '{query}'")
        results = await client.search_with_acl(query=query, **scenario['params'])

        print(f"找到 {results['total_found']} 个结果:")
        for result in results['results']:
            metadata = result['metadata']
            print(f"  - [{metadata.get('data_classification', '?')}] {metadata.get('title', 'No Title')}")

    print()


async def example_gateway_integration():
    """Gateway集成示例"""
    print("=== Gateway集成示例 ===\n")

    client = LiteRAGClient()

    # 1. 使用Gateway兼容的检索接口
    print("1. 使用Gateway检索接口...")

    response = await client.search("AI Gateway的功能")
    print(f"标准搜索结果: {response['total_found']} 个")

    # 2. Gateway兼容的retrieve接口
    print("\n2. Gateway兼容的 /retrieve 接口...")

    async with httpx.AsyncClient() as http:
        response = await http.post(
            f"{client.base_url}/api/v1/retrieve",
            json={
                "query": "AI Gateway的功能",
                "top_k": 3,
                "user": {
                    "user_id": "test_user",
                    "department": "技术部"
                }
            }
        )

        result = response.json()
        print(f"检索到 {result['total']} 个文档片段")

        for passage in result['passages']:
            print(f"  - [{passage['score']:.4f}] {passage['content'][:60]}...")

    print()


async def main():
    """运行所有示例"""
    try:
        # 运行基础示例
        await example_basic_usage()

        # 运行ACL示例
        await example_acl_search()

        # 运行Gateway集成示例
        await example_gateway_integration()

        # 显示统计信息
        print("=== 服务统计 ===")
        client = LiteRAGClient()
        stats = await client.get_stats()
        print(f"总文档数: {stats['total_documents']}")
        print(f"嵌入维度: {stats['embedding_dimension']}")
        print(f"文本块大小: {stats['chunk_size']}")

    except httpx.ConnectError:
        print("错误: 无法连接到Lite RAG服务")
        print("请确保服务正在运行: docker-compose up -d")
    except Exception as e:
        print(f"错误: {e}")


if __name__ == "__main__":
    asyncio.run(main())
