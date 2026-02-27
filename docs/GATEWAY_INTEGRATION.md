# Gateway集成配置指南

本文档说明如何将Lite RAG与AI Gateway集成。

---

## 方案一: 使用Docker Compose集成

### 1. 修改Gateway的docker-compose.yml

在Gateway项目的docker-compose.yml中添加Lite RAG服务：

```yaml
services:
  # ... Gateway和其他服务 ...

  lite-rag:
    build: ./lite_rag
    ports:
      - "8020:8020"
    environment:
      - EMBEDDING_TYPE=sentence_transformer
      - EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
      - VECTOR_STORE=chroma
      - CHROMA_PERSIST_DIR=/app/data/chroma
      - CHUNK_SIZE=500
      - CHUNK_OVERLAP=50
    volumes:
      - ./lite_rag/data:/app/data
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8020/api/v1/health"]
      interval: 30s
      timeout: 10s
      retries: 3

  # 修改gateway服务的依赖
  gateway:
    # ... 其他配置 ...
    environment:
      # 添加RAG服务地址
      - RAG_BASE_URL=http://lite-rag:8020
    depends_on:
      # ... 其他依赖 ...
      - lite-rag
```

### 2. 配置Gateway策略

在 `gateway/configs/policies.yaml` 中添加RAG配置：

```yaml
routing:
  # 使用RAG增强知识查询
  - name: "rag_for_knowledge"
    when:
      purpose: ["knowledge", "faq"]
    then:
      rag_enabled: true
      rag_collection: "default"
      require_citations: false

  # 机密数据使用RAG + 内部模型
  - name: "rag_with_internal_model"
    when:
      data_classification: ["internal", "restricted"]
    then:
      provider: "internal"
      model: "local-model"
      rag_enabled: true
      require_citations: true
```

---

## 方案二: 独立部署Lite RAG

### 1. 启动Lite RAG

```bash
cd lite_rag
docker-compose up -d
```

### 2. 配置Gateway

在Gateway的环境中设置RAG服务地址：

```bash
# 环境变量
export RAG_BASE_URL=http://localhost:8020

# 或在docker-compose.yml中
environment:
  - RAG_BASE_URL=http://host.docker.internal:8020  # Docker访问宿主机
```

---

## 配置验证

### 1. 检查Lite RAG服务

```bash
curl http://localhost:8020/api/v1/health
```

预期响应:
```json
{
  "status": "healthy",
  "stats": {
    "total_documents": 0,
    "embedding_dimension": 384,
    "chunk_size": 500,
    "chunk_overlap": 50
  }
}
```

### 2. 测试添加文档

```bash
curl -X POST http://localhost:8020/api/v1/documents/text \
  -H "Content-Type: application/json" \
  -d '{
    "text": "AI Gateway是一个企业级AI服务网关。",
    "metadata": {"title": "测试文档"}
  }'
```

### 3. 测试检索

```bash
curl -X POST http://localhost:8020/api/v1/documents/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "什么是AI Gateway？",
    "top_k": 3
  }'
```

### 4. 测试Gateway集成

通过Gateway发起带RAG的请求：

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer test-tenant:test-user:tech-dept:developer" \
  -d '{
    "model": "auto",
    "messages": [
      {"role": "user", "content": "介绍一下AI Gateway"}
    ],
    "metadata": {
      "purpose": "knowledge"
    }
  }'
```

---

## 完整配置示例

### gateway/configs/policies.yaml

```yaml
version: "1.0"

access:
  # 默认访问控制
  - name: "default_access"
    allow: ["*"]
    default:
      purpose: "general"
      data_classification: "public"

routing:
  # 知识查询使用RAG
  - name: "knowledge_with_rag"
    when:
      purpose: ["knowledge", "faq", "documentation"]
    then:
      provider: "external"  # 或 zhipu
      model: "gpt-4o-mini"
      rag_enabled: true
      rag_collection: "default"
      require_citations: true
      io_profile: "default"

  # 内部文档查询 (ACL + RAG)
  - name: "internal_docs_rag"
    when:
      purpose: ["internal_knowledge"]
      data_classification: ["internal"]
    then:
      provider: "internal"
      model: "local-model"
      rag_enabled: true
      require_citations: true
      io_profile: "strict"

  # 一般对话 (不使用RAG)
  - name: "general_chat"
    when:
      purpose: ["general"]
    then:
      provider: "zhipu"
      model: "zhipu-glm4-flash"
      rag_enabled: false
      io_profile: "default"

io_profiles:
  default:
    input:
      enabled_guards: ["pii", "secrets"]
      redact_enabled: true
    output:
      enabled_guards: ["pii"]
      redact_enabled: true
      require_json_schema_if_provided: true

  strict:
    input:
      enabled_guards: ["pii", "secrets", "toxic_content"]
      block_on_violation: true
    output:
      enabled_guards: ["pii", "secrets"]
      require_citations_if_rag: true
```

---

## 常见问题

### Q: Gateway无法连接到Lite RAG?

**A**: 检查网络配置：
- Docker网络: 确保两个服务在同一网络或使用服务名
- 端口映射: 确认8020端口正确映射
- 防火墙: 检查防火墙规则

### Q: RAG返回的结果为空?

**A**: 可能原因：
1. Lite RAG中没有索引文档 - 先添加文档
2. 查询与文档差异太大 - 调整 `min_score` 参数
3. ACL过滤限制 - 检查权限配置

### Q: 响应速度慢?

**A**: 优化建议：
1. 使用更小的嵌入模型 (如 all-MiniLM-L6-v2)
2. 减少检索数量 (`top_k`)
3. 增加最小分数阈值 (`min_score`)
4. 使用嵌入缓存

### Q: 如何选择嵌入模型?

**A**: 根据场景选择：
- **中文为主**: paraphrase-multilingual-MiniLM-L12-v2
- **英文为主**: all-MiniLM-L6-v2 (最快)
- **高质量**: all-mpnet-base-v2 (较慢)
- **多语言**: paraphrase-multilingual-MiniLM-L12-v2

---

## 性能调优

### 1. 嵌入模型选择

| 场景 | 推荐模型 | 维度 | 速度 |
|------|----------|------|------|
| 快速响应 | all-MiniLM-L6-v2 | 384 | ⚡⚡⚡ |
| 中文场景 | paraphrase-multilingual-MiniLM-L12-v2 | 384 | ⚡⚡ |
| 高质量 | all-mpnet-base-v2 | 768 | ⚡ |

### 2. 文本分割参数

```yaml
# 短文档 (如FAQ)
CHUNK_SIZE: 300
CHUNK_OVERLAP: 50

# 长文档 (如技术手册)
CHUNK_SIZE: 800
CHUNK_OVERLAP: 100

# 默认
CHUNK_SIZE: 500
CHUNK_OVERLAP: 50
```

### 3. 检索参数

```python
# 高精度 (慢)
{
  "top_k": 10,
  "min_score": 0.7
}

# 平衡 (推荐)
{
  "top_k": 5,
  "min_score": 0.5
}

# 快速 (可能遗漏)
{
  "top_k": 3,
  "min_score": 0.3
}
```

---

## 监控和日志

### Lite RAG健康检查

```bash
# 添加到监控系统
watch -n 5 'curl -s http://localhost:8020/api/v1/health | jq'
```

### Gateway集成日志

Gateway会记录RAG调用：

```
INFO:rag_call: request_id=xxx, query="查询内容", documents_count=5
INFO:provider_call: request_id=xxx, provider=zhipu, model=glm4
```

---

## 下一步

1. **添加文档**: 使用Lite RAG的API添加知识文档
2. **测试检索**: 验证搜索结果质量
3. **配置策略**: 在Gateway中配置RAG使用场景
4. **监控性能**: 观察响应时间和资源使用
5. **优化参数**: 根据实际效果调整配置
