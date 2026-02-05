-- Qwen3-TTS 声音克隆系统 - 数据库初始化脚本
-- 在 MySQL 服务器上执行

-- 创建数据库
CREATE DATABASE IF NOT EXISTS qwen_tts DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE qwen_tts;

-- 1. 用户表
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    invitation_code VARCHAR(32) COMMENT '使用的邀请码',
    daily_quota INT DEFAULT 5 COMMENT '每日配额',
    is_active BOOLEAN DEFAULT TRUE COMMENT '账号状态',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_username (username),
    INDEX idx_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表';

-- 2. 邀请码表
CREATE TABLE IF NOT EXISTS invitation_codes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(32) UNIQUE NOT NULL,
    max_uses INT DEFAULT 1 COMMENT '最大使用次数',
    used_count INT DEFAULT 0 COMMENT '已使用次数',
    expires_at TIMESTAMP NULL COMMENT '过期时间',
    created_by INT DEFAULT NULL COMMENT '创建者(管理员ID)',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='邀请码表';

-- 3. 任务记录表
CREATE TABLE IF NOT EXISTS tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    task_id VARCHAR(64) UNIQUE NOT NULL COMMENT 'UUID',
    reference_audio_path VARCHAR(255) COMMENT '参考音频路径',
    reference_text TEXT COMMENT '参考文本',
    target_text TEXT COMMENT '目标文本',
    result_audio_path VARCHAR(255) COMMENT '结果音频路径',
    status VARCHAR(20) DEFAULT 'pending' COMMENT 'pending/processing/completed/failed',
    processing_time INT COMMENT '处理耗时(秒)',
    error_message TEXT COMMENT '错误信息',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_user_id (user_id),
    INDEX idx_task_id (task_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='任务记录表';

-- 4. 使用日志表
CREATE TABLE IF NOT EXISTS usage_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    action VARCHAR(50) COMMENT 'login/clone/download',
    ip_address VARCHAR(45) COMMENT '支持IPv6',
    user_agent TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_user_date (user_id, created_at),
    INDEX idx_ip_date (ip_address, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='使用日志表';

-- 插入初始邀请码（供测试使用）
INSERT INTO invitation_codes (code, max_uses, expires_at) VALUES
    ('ADMIN2026', 1, '2026-12-31 23:59:59'),
    ('TEST001', 5, '2026-06-30 23:59:59'),
    ('TEST002', 5, '2026-06-30 23:59:59'),
    ('TEST003', 5, '2026-06-30 23:59:59'),
    ('WELCOME2026', 10, '2026-12-31 23:59:59');

-- 创建 MySQL 用户并授权（如果还未创建）
-- 请根据实际情况修改密码和允许的 IP 地址
CREATE USER IF NOT EXISTS 'qwen_tts'@'%' IDENTIFIED BY 'qwen_tts';
GRANT ALL PRIVILEGES ON qwen_tts.* TO 'qwen_tts'@'%';
FLUSH PRIVILEGES;

-- 查看表结构
SHOW TABLES;

-- 显示初始邀请码
SELECT code, max_uses, used_count, expires_at FROM invitation_codes;

-- 完成提示
SELECT '✅ 数据库初始化完成！' AS status;
SELECT CONCAT('📊 共创建 ', COUNT(*), ' 张表') AS info FROM information_schema.tables WHERE table_schema = 'qwen_tts';
SELECT CONCAT('🎫 共创建 ', COUNT(*), ' 个邀请码') AS info FROM invitation_codes;
