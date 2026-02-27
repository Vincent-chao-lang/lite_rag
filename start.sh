#!/bin/bash

# Lite RAG 启动脚本

set -e

echo "==================================="
echo "Lite RAG - 轻量级RAG服务"
echo "==================================="
echo ""

# 颜色定义
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# 检查Docker是否安装
if ! command -v docker &> /dev/null; then
    echo -e "${RED}错误: Docker未安装${NC}"
    echo "请先安装Docker: https://docs.docker.com/get-docker/"
    exit 1
fi

# 检查Docker Compose是否可用
if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
    echo -e "${RED}错误: Docker Compose未安装${NC}"
    echo "请先安装Docker Compose"
    exit 1
fi

# 使用 docker compose 或 docker-compose
if docker compose version &> /dev/null; then
    DOCKER_COMPOSE="docker compose"
else
    DOCKER_COMPOSE="docker-compose"
fi

# 创建必要的目录
echo -e "${YELLOW}创建数据目录...${NC}"
mkdir -p data/chroma
mkdir -p documents

# 复制环境变量文件（如果不存在）
if [ ! -f .env ]; then
    echo -e "${YELLOW}创建.env文件...${NC}"
    cp .env.example .env
    echo -e "${GREEN}已创建.env文件，请根据需要修改配置${NC}"
fi

# 构建和启动
echo ""
echo -e "${YELLOW}构建和启动服务...${NC}"
$DOCKER_COMPOSE up -d --build

# 等待服务启动
echo ""
echo -e "${YELLOW}等待服务启动...${NC}"
sleep 5

# 检查服务状态
if curl -s http://localhost:8020/api/v1/health > /dev/null; then
    echo -e "${GREEN}✓ Lite RAG服务已成功启动！${NC}"
    echo ""
    echo "服务地址: http://localhost:8020"
    echo "API文档: http://localhost:8020/docs"
    echo ""
    echo "常用命令:"
    echo "  查看日志: $DOCKER_COMPOSE logs -f"
    echo "  停止服务: $DOCKER_COMPOSE down"
    echo "  重启服务: $DOCKER_COMPOSE restart"
    echo ""
    echo "快速开始:"
    echo "  1. 运行示例: python examples.py"
    echo "  2. 添加文档: 查看 README.md"
else
    echo -e "${RED}✗ 服务启动失败${NC}"
    echo "请查看日志: $DOCKER_COMPOSE logs"
    exit 1
fi
