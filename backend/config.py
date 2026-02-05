"""
配置文件 - 管理所有环境变量和应用配置
"""
import os
from typing import Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """应用配置"""
    
    # MySQL 配置 (外部服务器)
    MYSQL_HOST: str = os.getenv("MYSQL_HOST", "localhost")
    MYSQL_PORT: int = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER: str = os.getenv("MYSQL_USER", "qwen_user")
    MYSQL_PASSWORD: str = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DATABASE: str = os.getenv("MYSQL_DATABASE", "qwen_tts")
    
    # Redis 配置 (外部服务器)
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_PASSWORD: Optional[str] = os.getenv("REDIS_PASSWORD", None)
    REDIS_DB: int = int(os.getenv("REDIS_DB", "0"))
    
    # JWT 配置
    JWT_SECRET: str = os.getenv("JWT_SECRET", "your-secret-key-change-in-production")
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_DAYS: int = int(os.getenv("JWT_EXPIRE_DAYS", "7"))
    
    # 模型配置
    MODEL_NAME: str = os.getenv("MODEL_NAME", "Qwen/Qwen3-TTS-12Hz-1.7B-Base")
    MODEL_CACHE_DIR: str = os.getenv("MODEL_CACHE_DIR", "/root/.cache/huggingface")
    
    # 业务配置
    DAILY_QUOTA: int = int(os.getenv("DAILY_QUOTA", "50"))  # 每日配额（调整为50次）
    MAX_TEXT_LENGTH: int = int(os.getenv("MAX_TEXT_LENGTH", "500"))  # 最大文本长度（调整为500字）
    MAX_AUDIO_SIZE_MB: int = int(os.getenv("MAX_AUDIO_SIZE_MB", "10"))  # 最大音频大小
    MIN_AUDIO_DURATION: float = float(os.getenv("MIN_AUDIO_DURATION", "3.0"))  # 最小音频时长（秒）
    MAX_AUDIO_DURATION: float = float(os.getenv("MAX_AUDIO_DURATION", "30.0"))  # 最大音频时长（秒）
    
    # 文件路径配置
    UPLOAD_DIR: str = "/app/uploads"
    OUTPUT_DIR: str = "/app/outputs"
    
    # CORS 配置
    CORS_ORIGINS: list = ["*"]  # 生产环境建议改为具体域名
    
    @property
    def DATABASE_URL(self) -> str:
        """生成 MySQL 连接 URL"""
        return f"mysql+pymysql://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}?charset=utf8mb4"
    
    @property
    def REDIS_URL(self) -> str:
        """生成 Redis 连接 URL"""
        if self.REDIS_PASSWORD:
            return f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# 全局配置实例
settings = Settings()
