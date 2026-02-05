#!/bin/bash
# Qwen3-TTS 声音克隆系统 - 部署脚本

set -e

echo "=========================================="
echo "  Qwen3-TTS 声音克隆系统 - 自动部署"
echo "=========================================="
echo ""

# 检查 Docker
if ! command -v docker &> /dev/null; then
    echo "❌ 未安装 Docker，请先安装 Docker"
    exit 1
fi

if ! docker compose version &> /dev/null; then
    echo "❌ Docker Compose 不可用，请确保 Docker 已正确安装"
    exit 1
fi

# 检查 .env 文件
if [ ! -f .env ]; then
    echo "⚠️  未找到 .env 文件，正在创建..."
    cp .env.example .env
    echo "📝 请编辑 .env 文件，填写 MySQL、Redis 等配置"
    echo "   特别是 JWT_SECRET 必须修改为随机密钥！"
    echo ""
    read -p "按回车键继续编辑 .env 文件..."
    ${EDITOR:-nano} .env
fi

# 创建必要的目录
echo "📁 创建数据目录..."
mkdir -p data/models data/uploads data/outputs
chmod -R 755 data

# 增加 swap（可选）
echo ""
read -p "是否增加 8GB swap？(y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    if [ ! -f /swapfile ]; then
        echo "💾 创建 swap 文件（需要 sudo 权限）..."
        sudo dd if=/dev/zero of=/swapfile bs=1G count=8
        sudo chmod 600 /swapfile
        sudo mkswap /swapfile
        sudo swapon /swapfile
        echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
        sudo sysctl vm.swappiness=10
        echo 'vm.swappiness=10' | sudo tee -a /etc/sysctl.conf
        echo "✅ Swap 创建完成"
    else
        echo "ℹ️  Swap 文件已存在，跳过"
    fi
fi

# 构建镜像
echo ""
echo "🔨 构建 Docker 镜像..."
docker compose build

# 启动服务
echo ""
echo "🚀 启动服务..."
docker compose up -d

# 等待服务启动
echo ""
echo "⏳ 等待服务启动（首次启动需要下载模型，可能需要 10-30 分钟）..."
echo "   您可以使用以下命令查看日志："
echo "   docker compose logs -f qwen-tts-backend"
echo ""

# 显示状态
sleep 5
docker compose ps

echo ""
echo "=========================================="
echo "✅ 部署完成！"
echo "=========================================="
echo ""
echo "📋 下一步操作："
echo ""
echo "1. 初始化数据库（在 MySQL 服务器上执行）："
echo "   mysql -u root -p < init.sql"
echo ""
echo "2. 部署前端文件："
echo "   sudo mkdir -p /usr/share/nginx/html/qwen-tts"
echo "   sudo cp frontend/index.html /usr/share/nginx/html/qwen-tts/"
echo "   sudo mkdir -p /data/qwen-tts/outputs"
echo "   sudo chmod 755 /data/qwen-tts/outputs"
echo ""
echo "3. 配置 Nginx（将 nginx.conf 内容添加到配置文件）："
echo "   sudo nano /etc/nginx/conf.d/qwen-tts.conf"
echo "   sudo nginx -t"
echo "   sudo nginx -s reload"
echo ""
echo "4. 查看后端日志："
echo "   docker compose logs -f qwen-tts-backend"
echo ""
echo "5. 访问服务："
echo "   http://your-server-ip/"
echo ""
echo "初始邀请码: TEST001, TEST002, WELCOME2026"
echo ""
echo "=========================================="
