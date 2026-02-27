#!/bin/bash

# Lite RAG 快速测试脚本

set -e

BASE_URL="${BASE_URL:-http://localhost:8020}"

echo "==================================="
echo "Lite RAG API 测试"
echo "==================================="
echo ""

# 颜色定义
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

# 测试函数
test_api() {
    local name="$1"
    local method="$2"
    local endpoint="$3"
    local data="$4"

    echo -e "${YELLOW}测试: $name${NC}"

    if [ -z "$data" ]; then
        response=$(curl -s -X "$method" "$BASE_URL$endpoint" \
            -H "Content-Type: application/json")
    else
        response=$(curl -s -X "$method" "$BASE_URL$endpoint" \
            -H "Content-Type: application/json" \
            -d "$data")
    fi

    echo "$response" | jq '.' 2>/dev/null || echo "$response"
    echo ""
}

# 1. 健康检查
echo -e "${GREEN}1. 健康检查${NC}"
test_api "健康检查" "GET" "/api/v1/health"

# 2. 添加文档
echo -e "${GREEN}2. 添加测试文档${NC}"
test_api "添加文档1" "POST" "/api/v1/documents/text" \
    '{"text": "AI Gateway是一个企业级AI服务网关，提供统一的模型接入、权限控制和RAG集成。", "metadata": {"title": "AI Gateway介绍", "category": "产品"}}'

test_api "添加文档2" "POST" "/api/v1/documents/text" \
    '{"text": "Lite RAG是轻量级的检索增强生成服务，支持多种文档格式和ACL权限控制。", "metadata": {"title": "Lite RAG介绍", "category": "产品"}}'

test_api "添加文档3" "POST" "/api/v1/documents/text" \
    '{"text": "RAG技术结合了检索和生成，可以提供更准确、更有依据的回答。向量数据库使用嵌入向量来存储和检索文档。", "metadata": {"title": "RAG技术", "category": "技术"}}'

# 等待索引完成
echo -e "${YELLOW}等待索引完成...${NC}"
sleep 3

# 3. 搜索测试
echo -e "${GREEN}3. 搜索测试${NC}"
test_api "搜索: AI Gateway" "POST" "/api/v1/documents/search" \
    '{"query": "什么是AI Gateway？", "top_k": 3}'

test_api "搜索: RAG功能" "POST" "/api/v1/documents/search" \
    '{"query": "RAG有哪些功能？", "top_k": 3}'

test_api "搜索: 过滤产品类别" "POST" "/api/v1/documents/search" \
    '{"query": "产品介绍", "top_k": 5, "filter": {"category": "产品"}}'

# 4. ACL搜索测试
echo -e "${GREEN}4. ACL搜索测试${NC}"

# 先添加带ACL的文档
test_api "添加公开文档" "POST" "/api/v1/documents/text" \
    '{"text": "这是一份公开的产品介绍文档，所有人都可以访问。", "metadata": {"title": "公开文档", "data_classification": "public", "department": "市场部"}}'

test_api "添加内部文档" "POST" "/api/v1/documents/text" \
    '{"text": "这是技术部的内部文档，包含技术实现细节。", "metadata": {"title": "内部文档", "data_classification": "internal", "department": "技术部"}}'

sleep 2

test_api "ACL搜索: 技术部用户" "POST" "/api/v1/documents/search/acl" \
    '{"query": "文档", "user_id": "user1", "department": "技术部", "data_classification": "internal", "top_k": 5}'

# 5. 统计信息
echo -e "${GREEN}5. 统计信息${NC}"
test_api "获取统计" "GET" "/api/v1/documents/stats"

# 6. Gateway兼容接口测试
echo -e "${GREEN}6. Gateway兼容接口测试${NC}"
test_api "Gateway /retrieve 接口" "POST" "/api/v1/retrieve" \
    '{"query": "AI Gateway", "top_k": 3}'

test_api "Gateway /query 接口" "POST" "/api/v1/query" \
    '{"query": "RAG技术", "top_k": 3}'

echo -e "${GREEN}==================================="
echo "✓ 所有测试完成！"
echo "===================================${NC}"
