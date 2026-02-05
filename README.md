# Qwen3-TTS 声音克隆系统

基于 **Qwen3-TTS-12Hz-1.7B-Base** 模型的声音克隆服务，支持 3 秒快速克隆任意人声。

## 📋 功能特性

- ✅ **3秒声音克隆**：上传 3-10 秒参考音频即可克隆声音
- ✅ **邀请码机制**：控制用户注册，防止滥用
- ✅ **配额管理**：每用户每日限制使用次数
- ✅ **历史记录**：查看所有生成记录
- ✅ **JWT 认证**：安全的用户认证系统
- ✅ **前后端分离**：Vue 3 前端 + FastAPI 后端
- ✅ **Docker 部署**：一键启动，环境隔离

## 🏗️ 系统架构

```
用户浏览器
    ↓
Nginx (静态文件 + 反向代理)
    ↓
FastAPI 后端 (Docker)
    ↓
MySQL + Redis (外部服务器)
```

## 📦 技术栈

### 后端
- FastAPI (异步 Web 框架)
- SQLAlchemy + PyMySQL (数据库 ORM)
- Redis (缓存和限流)
- PyJWT (用户认证)
- Qwen-TTS (模型推理)
- PyTorch (CPU 版本)

### 前端
- Vue 3 (CDN 版本)
- Axios (HTTP 请求)
- 原生 JavaScript

### 部署
- Docker + Docker Compose
- Nginx (反向代理)
- MySQL (外部)
- Redis (外部)

## 🚀 快速开始

### 1. 准备工作

确保已安装：
- Docker 和 Docker Compose
- Nginx
- MySQL (外部服务器)
- Redis (外部服务器)

服务器要求：
- **内存**: 8GB+ (建议增加 swap)
- **硬盘**: 20GB+ (模型约 7GB)
- **CPU**: 4核+

### 2. 初始化数据库

在 MySQL 服务器上执行：

```bash
mysql -u root -p < init.sql
```

⚠️ 注意修改 `init.sql` 中的用户密码和允许的 IP 地址！

### 3. 配置环境变量

复制环境变量模板：

```bash
cp .env.example .env
```

编辑 `.env` 文件，填写真实配置：

```bash
# MySQL 配置
MYSQL_HOST=your-mysql-server-ip
MYSQL_PASSWORD=your-strong-mysql-password

# Redis 配置
REDIS_HOST=your-redis-server-ip
REDIS_PASSWORD=your-redis-password

# JWT 密钥（重要！必须修改）
JWT_SECRET=your-random-secret-key-at-least-32-characters
```

生成 JWT 密钥：

```bash
openssl rand -hex 32
```

### 4. 增加 Swap（重要！）

8GB 内存不够，需要增加 swap：

```bash
# 创建 8GB swap
sudo dd if=/dev/zero of=/swapfile bs=1G count=8
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile

# 永久生效
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

# 调整 swappiness
sudo sysctl vm.swappiness=10
echo 'vm.swappiness=10' | sudo tee -a /etc/sysctl.conf
```

### 5. 创建数据目录

在启动容器前，需要先创建数据目录：

```bash
# 创建统一的数据目录
sudo mkdir -p /data/qwen-tts/models    # 模型缓存
sudo mkdir -p /data/qwen-tts/uploads   # 临时上传文件
sudo mkdir -p /data/qwen-tts/outputs   # 生成的音频文件

# 设置权限（重要！容器需要写入权限）
sudo chmod -R 755 /data/qwen-tts
```

**说明**：
- `/data/qwen-tts/models`: 存放下载的 Qwen-TTS 模型（约 7GB），避免每次重启重新下载
- `/data/qwen-tts/uploads`: 用户上传的参考音频（临时，会自动清理）
- `/data/qwen-tts/outputs`: 生成的音频文件，Nginx 会从这里提供文件下载

### 6. 部署前端

```bash
# 创建前端目录
sudo mkdir -p /usr/share/nginx/html/qwen-tts

# 复制前端文件
sudo cp frontend/index.html /usr/share/nginx/html/qwen-tts/
```

### 7. 配置 Nginx

将 `nginx.conf` 中的内容添加到你的 Nginx 配置：

```bash
# 编辑 Nginx 配置
sudo nano /etc/nginx/conf.d/qwen-tts.conf

# 复制 nginx.conf 的内容，并修改：
# - server_name（域名或 IP）
# - proxy_pass 中的容器名称
# - /files/ 的 alias 路径

# 测试配置
sudo nginx -t

# 重载配置
sudo nginx -s reload
```

### 8. 启动后端服务

```bash
# 构建并启动容器
docker compose up -d

# 查看日志（首次启动会下载模型，需要等待）
docker compose logs -f qwen-tts-backend
```

⏰ **首次启动需要下载模型（约 7GB），可能需要 10-30 分钟，请耐心等待！**

日志中看到 `✅ 模型加载成功！` 表示启动完成。

### 9. 访问服务

打开浏览器访问：

```
http://your-server-ip/
```

使用初始邀请码注册：
- `TEST001`
- `TEST002`
- `WELCOME2026`

## 📝 使用说明

### 注册账号

1. 点击"注册"标签
2. 填写用户名、邮箱、密码
3. 输入邀请码（如 `TEST001`）
4. 点击"注册"

### 声音克隆

1. 登录账号
2. 上传参考音频（3-10 秒，wav/mp3/flac）
3. 输入参考音频的文字内容
4. 输入要合成的目标文本（最多 100 字）
5. 点击"开始克隆"
6. 等待 1-2 分钟（CPU 推理较慢）
7. 生成完成后可播放和下载

### 配额说明

- 每用户每日默认 **5 次**配额
- 每日零点自动重置
- 管理员可在数据库中调整 `users.daily_quota`

## 🔧 管理操作

### 生成邀请码

```sql
-- 连接 MySQL
mysql -u qwen_user -p qwen_tts

-- 生成新邀请码
INSERT INTO invitation_codes (code, max_uses, expires_at) 
VALUES ('NEW2026', 10, '2026-12-31 23:59:59');
```

### 查看用户统计

```sql
-- 用户列表
SELECT id, username, email, daily_quota, is_active, created_at 
FROM users 
ORDER BY created_at DESC;

-- 任务统计
SELECT 
    u.username,
    COUNT(t.id) as total_tasks,
    SUM(CASE WHEN t.status = 'completed' THEN 1 ELSE 0 END) as completed,
    AVG(t.processing_time) as avg_time
FROM users u
LEFT JOIN tasks t ON u.id = t.user_id
GROUP BY u.id;
```

### 调整用户配额

```sql
-- 增加特定用户配额
UPDATE users SET daily_quota = 10 WHERE username = 'vip_user';

-- 禁用用户
UPDATE users SET is_active = FALSE WHERE username = 'bad_user';
```

### 清理旧文件

```bash
# 清理 7 天前的音频文件
find /data/qwen-tts/outputs -name "*.wav" -mtime +7 -delete

# 清理临时上传文件
find /data/qwen-tts/uploads -name "*" -mtime +1 -delete
```

## 🐛 故障排查

### 1. 容器启动失败

```bash
# 查看日志
docker compose logs qwen-tts-backend

# 常见问题：
# - 内存不足 → 增加 swap
# - 连接不上 MySQL/Redis → 检查 IP、端口、密码
# - 模型下载失败 → 检查网络，或手动下载模型
```

### 2. 推理超时

- CPU 推理慢是正常的（60-120秒）
- 如果超过 3 分钟，检查内存是否不足
- 查看 `docker stats` 确认资源使用

### 3. Nginx 502 错误

```bash
# 检查后端容器是否运行
docker ps | grep qwen-tts-backend

# 检查网络连接
docker exec -it qwen-tts-backend curl http://localhost:8000/

# 检查 Nginx 配置中的 proxy_pass 地址
```

### 4. 音频文件 404

- 确认 Nginx 配置中 `/files/` 的 alias 路径正确
- 确认 `docker compose` 配置中的 volumes 挂载路径一致
- 检查目录权限：`chmod 755 /data/qwen-tts/outputs`

## 📊 性能优化

### 1. 模型量化（可选）

如果推理太慢，可以尝试 INT8 量化：

```python
# 在 main.py 的 load_model() 中添加
import torch.quantization
tts_model = torch.quantization.quantize_dynamic(
    tts_model, 
    {torch.nn.Linear}, 
    dtype=torch.qint8
)
```

### 2. 减少内存占用

```yaml
# docker compose 配置
environment:
  - PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512
```

### 3. 更快的模型（可选）

如果 1.7B 太慢，可以改用 0.6B：

```bash
# .env
MODEL_NAME=Qwen/Qwen3-TTS-12Hz-0.6B-Base
```

## 🔒 安全建议

1. **修改默认密码**
   - MySQL 密码
   - Redis 密码
   - JWT Secret

2. **启用 HTTPS**
   ```bash
   # 使用 Let's Encrypt
   sudo certbot --nginx -d your-domain.com
   ```

3. **防火墙配置**
   ```bash
   # 只开放 80/443 端口
   sudo firewall-cmd --permanent --add-service=http
   sudo firewall-cmd --permanent --add-service=https
   sudo firewall-cmd --reload
   ```

4. **定期备份数据库**
   ```bash
   mysqldump -u qwen_user -p qwen_tts > backup_$(date +%Y%m%d).sql
   ```

## 📈 未来扩展

- [ ] 管理员后台界面
- [ ] 邮件通知功能
- [ ] 音频质量评分
- [ ] 批量处理接口
- [ ] WebSocket 实时进度
- [ ] 音频后处理（降噪、增强）
- [ ] 多语言支持

## 🤝 技术支持

遇到问题？

1. 查看日志：`docker compose logs -f`
2. 检查系统资源：`docker stats`
3. 查看数据库连接：`mysql -u qwen_user -p -h your-mysql-ip`
4. 测试 Redis：`redis-cli -h your-redis-ip -a password`

## 📄 许可证

本项目基于 Apache-2.0 许可证开源。

Qwen3-TTS 模型遵循 [Qwen License](https://github.com/QwenLM/Qwen3-TTS/blob/main/LICENSE)。

## ⚠️ 免责声明

- 本系统仅供学习研究使用
- 禁止用于非法用途，包括但不限于伪造他人声音、诈骗等
- 用户对生成的内容承担全部法律责任
- 请遵守当地法律法规
