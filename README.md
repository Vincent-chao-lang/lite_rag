# Lite RAG - 轻量级RAG服务

> 基于AI Gateway的轻量级RAG检索服务

---

## 简介

Lite RAG是一个轻量级的RAG (Retrieval-Augmented Generation) 服务，专为与AI Gateway集成设计。它提供了简单易用的文档管理和向量检索功能。

### 核心特性

- ✅ **多格式文档支持**: TXT, Markdown, PDF, DOCX
- ✅ **轻量级嵌入模型**: 使用Sentence Transformer，无需GPU
- ✅ **向量存储**: ChromaDB持久化存储
- ✅ **ACL感知检索**: 支持权限控制的检索
- ✅ **Gateway集成**: 完全兼容AI Gateway的RAG接口
- ✅ **易于部署**: 单个Docker容器即可运行

---

## 快速开始

### Docker部署 (推荐)

```bash
# 克隆项目
git clone <repository-url>
cd ai-gateway-full-engineering/lite_rag

# 启动服务
docker-compose up -d

# 查看日志
docker-compose logs -f
```

### 本地开发

```bash
# 安装依赖
pip install -r requirements.txt

# 启动服务
python -m app.main
```

服务将在 `http://localhost:8020` 启动。

---

## API文档

### 1. 添加文本

```bash
POST /api/v1/documents/text
Content-Type: application/json

{
  "text": "这是一段需要索引的文本内容...",
  "metadata": {
    "title": "文档标题",
    "category": "技术文档",
    "department": "技术部"
  }
}
```

**响应**:
```json
{
  "success": true,
  "documents_added": 1,
  "chunks_indexed": 5,
  "ids": ["uuid1", "uuid2", ...]
}
```

### 2. 上传文件

```bash
POST /api/v1/documents/file
Content-Type: multipart/form-data

file: <文件>
metadata: {"title": "文件标题", "department": "技术部"}
```

### 3. 向量搜索

```bash
POST /api/v1/documents/search
Content-Type: application/json

{
  "query": "如何使用RAG？",
  "top_k": 5,
  "min_score": 0.5,
  "filter": {
    "department": "技术部"
  }
}
```

**响应**:
```json
{
  "query": "如何使用RAG？",
  "results": [
    {
      "chunk_id": "doc_abc123_chunk_0",
      "content": "RAG是一种结合检索和生成的技术...",
      "metadata": {
        "source": "doc.txt",
        "chunk_id": "doc_abc123_chunk_0",
        "chunk_index": 0
      },
      "score": 0.8932
    }
  ],
  "total_found": 5
}
```

### 4. ACL感知搜索

```bash
POST /api/v1/documents/search/acl
Content-Type: application/json

{
  "query": "内部文档查询",
  "user_id": "user123",
  "department": "技术部",
  "app_id": "app1",
  "data_classification": "internal",
  "top_k": 5
}
```

### 5. Gateway兼容接口

#### 检索接口 (`/api/v1/retrieve`)

```bash
POST /api/v1/retrieve
Content-Type: application/json

{
  "query": "查询内容",
  "top_k": 5,
  "user": {
    "user_id": "user123",
    "department": "技术部"
  }
}
```

**响应** (Gateway格式):
```json
{
  "passages": [
    {
      "content": "检索到的文档内容...",
      "metadata": {...},
      "score": 0.8932
    }
  ],
  "total": 5
}
```

#### 查询接口 (`/api/v1/query`)

```bash
POST /api/v1/query
Content-Type: application/json

{
  "query": "查询内容",
  "top_k": 5
}
```

**响应** (包含构建的上下文):
```json
{
  "query": "查询内容",
  "context": "[来源: doc1.txt]\n内容1...\n\n[来源: doc2.txt]\n内容2...",
  "passages": [...],
  "total": 5
}
```

---

## 与Gateway集成

### 1. 配置Gateway

在Gateway的配置中添加RAG服务地址：

```yaml
# gateway/configs/policies.yaml
rag:
  enabled: true
  base_url: http://lite-rag:8020
  collection: default
```

### 2. 使用环境变量

```bash
# 在docker-compose.yml中
environment:
  - RAG_BASE_URL=http://lite-rag:8020
```

### 3. 策略配置中启用RAG

```yaml
# gateway/configs/policies.yaml
routing:
  - name: "use_rag_for_knowledge_questions"
    when:
      purpose: ["knowledge"]
    then:
      rag_enabled: true
      rag_collection: "default"
      require_citations: true
```

---

## 配置说明

### 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `PORT` | 服务端口 | `8020` |
| `EMBEDDING_TYPE` | 嵌入模型类型 | `sentence_transformer` |
| `EMBEDDING_MODEL` | 模型名称 | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` |
| `EMBEDDING_DEVICE` | 运行设备 | `cpu` |
| `VECTOR_STORE` | 向量存储类型 | `chroma` |
| `CHROMA_PERSIST_DIR` | ChromaDB数据目录 | `./data/chroma` |
| `CHUNK_SIZE` | 文本块大小 | `500` |
| `CHUNK_OVERLAP` | 文本块重叠 | `50` |

### 嵌入模型选择

**中文场景推荐**:
- `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384维，支持多语言)
- `sentence-transformers/distil-use-base-multilingual-cased-v2` (512维)

**英文场景推荐**:
- `sentence-transformers/all-MiniLM-L6-v2` (384维，最快)
- `sentence-transformers/all-mpnet-base-v2` (768维，效果最好)

**API方式**:
- OpenAI Embeddings (需要API密钥)
- 其他兼容API

---

## ACL权限控制

Lite RAG支持文档级别的权限控制：

### 数据级别

| 级别 | 说明 | 访问控制 |
|------|------|----------|
| `public` | 公开 | 所有人可访问 |
| `internal` | 内部 | 同部门可访问 |
| `restricted` | 受限 | 拥有者或同部门 |
| `secret` | 机密 | 仅拥有者 |

### 元数据设置

添加文档时设置ACL信息：

```json
{
  "text": "文档内容",
  "metadata": {
    "data_classification": "internal",
    "department": "技术部",
    "owner_id": "user123"
  }
}
```

---

## 示例代码

### Python客户端

```python
import httpx
import asyncio

async def search_documents(query: str):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:8020/api/v1/documents/search",
            json={
                "query": query,
                "top_k": 5
            }
        )
        return response.json()

# 使用
results = asyncio.run(search_documents("如何使用RAG？"))
print(results)
```

### 添加文档

```python
async def add_document(text: str, metadata: dict):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:8020/api/v1/documents/text",
            json={
                "text": text,
                "metadata": metadata
            }
        )
        return response.json()

# 使用
result = asyncio.run(add_document(
    "这是一段技术文档...",
    {"title": "技术文档", "department": "技术部"}
))
```

---

## 性能优化

### 1. 选择合适的模型

| 场景 | 推荐模型 | 维度 | 速度 |
|------|----------|------|------|
| 快速响应 | all-MiniLM-L6-v2 | 384 | ⚡⚡⚡ |
| 多语言 | paraphrase-multilingual-MiniLM-L12-v2 | 384 | ⚡⚡ |
| 高质量 | all-mpnet-base-v2 | 768 | ⚡ |

### 2. 调整文本块大小

- **短文档**: `chunk_size=300, chunk_overlap=50`
- **长文档**: `chunk_size=800, chunk_overlap=100`
- **默认**: `chunk_size=500, chunk_overlap=50`

### 3. 使用缓存

嵌入向量默认缓存10000条，可通过环境变量调整：

```bash
EMBEDDING_CACHE=50000
```

---

## 常见问题

### Q: 如何更换嵌入模型？

A: 修改 `.env` 文件中的 `EMBEDDING_MODEL` 变量，然后重启服务。首次使用会自动下载模型。

### Q: 数据持久化在哪里？

A: ChromaDB数据存储在 `./data/chroma` 目录，通过Docker volume挂载到宿主机。

### Q: 如何清空所有文档？

A: 调用删除接口：

```bash
curl -X DELETE http://localhost:8020/api/v1/documents
```

### Q: 支持哪些文件格式？

A: 支持 TXT, Markdown (.md), PDF, DOCX (.docx)。

### Q: 如何与现有Gateway集成？

A: 在Gateway的环境变量中设置 `RAG_BASE_URL=http://lite-rag:8020`，Gateway会自动调用。

---

## 许可证

MIT License
