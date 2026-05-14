from pydantic import BaseModel, Field
from typing import Optional, Dict, List

# ==================== 系统配置 Schema ====================

class DatabaseConfig(BaseModel):
    url: str = Field(..., description="数据库连接URL，例如 sqlite:///./data/app.db")

class RedisConfig(BaseModel):
    url: str = Field(..., description="Redis连接URL，例如 redis://localhost:6379/1")

class MinioConfig(BaseModel):
    endpoint: str = Field(..., description="MinIO服务器地址，例如 192.168.1.242:9000")
    access_key: str = Field(..., description="MinIO Access Key")
    secret_key: str = Field(..., description="MinIO Secret Key")
    bucket_name: str = Field(default="videos", description="MinIO Bucket名称")
    use_ssl: bool = Field(default=False, description="是否使用SSL")

class CeleryConfig(BaseModel):
    broker_url: str = Field(..., description="Celery Broker URL")
    result_backend: str = Field(..., description="Celery Result Backend URL")

class UploadConfig(BaseModel):
    chunk_size: int = Field(default=5242880, description="分片大小(字节)")
    max_size: int = Field(default=10737418240, description="最大上传大小(字节)")

class FFmpegConfig(BaseModel):
    ffmpeg_path: str = Field(default="ffmpeg", description="FFmpeg路径")
    ffprobe_path: str = Field(default="ffprobe", description="FFprobe路径")

class AppConfig(BaseModel):
    debug: bool = Field(default=True, description="调试模式")
    secret_key: str = Field(..., description="应用密钥")
    cors_origins: str = Field(default="*", description="CORS允许来源")

class SystemConfig(BaseModel):
    """系统完整配置"""
    app: AppConfig
    database: DatabaseConfig
    redis: RedisConfig
    minio: MinioConfig
    celery: CeleryConfig
    upload: UploadConfig
    ffmpeg: FFmpegConfig

class ConfigUpdateRequest(BaseModel):
    """配置更新请求"""
    section: str = Field(..., description="配置区块名称")
    config: Dict = Field(..., description="配置键值对")

class ConfigResponse(BaseModel):
    """配置响应"""
    success: bool
    message: str
    config: Optional[SystemConfig] = None

class ConnectionTestResult(BaseModel):
    """连接测试结果"""
    service: str
    success: bool
    message: str

class ConnectionTestResponse(BaseModel):
    """连接测试响应"""
    results: list[ConnectionTestResult]
    all_success: bool
