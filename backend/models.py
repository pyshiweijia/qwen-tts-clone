"""
数据库模型定义 - SQLAlchemy ORM
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Boolean, TIMESTAMP, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


class User(Base):
    """用户表"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(100), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    invitation_code = Column(String(32))  # 使用的邀请码
    daily_quota = Column(Integer, default=5)  # 每日配额
    is_active = Column(Boolean, default=True)  # 账号状态
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    tasks = relationship("Task", back_populates="user", cascade="all, delete-orphan")
    usage_logs = relationship("UsageLog", back_populates="user", cascade="all, delete-orphan")


class InvitationCode(Base):
    """邀请码表"""
    __tablename__ = "invitation_codes"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(32), unique=True, nullable=False, index=True)
    max_uses = Column(Integer, default=1)  # 最大使用次数
    used_count = Column(Integer, default=0)  # 已使用次数
    expires_at = Column(TIMESTAMP, nullable=True)  # 过期时间
    created_by = Column(Integer, nullable=True)  # 创建者 (管理员 ID)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)


class Task(Base):
    """任务记录表"""
    __tablename__ = "tasks"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id = Column(String(64), unique=True, nullable=False, index=True)  # UUID
    reference_audio_path = Column(String(255))  # 参考音频路径
    reference_text = Column(Text)  # 参考文本
    target_text = Column(Text)  # 目标文本
    result_audio_path = Column(String(255))  # 结果音频路径
    status = Column(String(20), default="pending")  # pending/completed/failed
    processing_time = Column(Integer)  # 处理耗时(秒)
    error_message = Column(Text)  # 错误信息
    created_at = Column(TIMESTAMP, default=datetime.utcnow, index=True)
    completed_at = Column(TIMESTAMP, nullable=True)
    
    # 关系
    user = relationship("User", back_populates="tasks")


class UsageLog(Base):
    """使用日志表"""
    __tablename__ = "usage_logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    action = Column(String(50))  # login/clone/download
    ip_address = Column(String(45))  # 支持 IPv6
    user_agent = Column(Text)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    
    # 关系
    user = relationship("User", back_populates="usage_logs")
    
    # 索引会在 init.sql 中创建
