import os
import secrets
from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Optional, List

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class Settings(BaseSettings):
    APP_NAME: str = "Video Converter API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    
    DATABASE_URL: str = f"sqlite:///{os.path.join(BASE_DIR, 'data', 'app.db')}"
    
    SECRET_KEY: Optional[str] = None
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    MINIO_ENDPOINT: Optional[str] = None
    MINIO_ACCESS_KEY: Optional[str] = None
    MINIO_SECRET_KEY: Optional[str] = None
    MINIO_BUCKET_NAME: str = "videos"
    MINIO_USE_SSL: bool = True
    MINIO_REGION: str = "us-east-1"
    
    CELERY_BROKER_URL: Optional[str] = None
    CELERY_RESULT_BACKEND: Optional[str] = None
    
    UPLOAD_CHUNK_SIZE: int = 5 * 1024 * 1024
    MAX_UPLOAD_SIZE: int = 10 * 1024 * 1024 * 1024
    UPLOAD_DIR: str = os.path.join(BASE_DIR, "uploads")
    TEMP_DIR: str = os.path.join(BASE_DIR, "temp")
    
    FFMPEG_PATH: str = "ffmpeg"
    FFPROBE_PATH: str = "ffprobe"
    
    PRESIGNED_URL_EXPIRATION: int = 3600
    
    CORS_ORIGINS: str = "*"
    
    REDIS_URL: Optional[str] = None
    
    @property
    def cors_origins_list(self) -> List[str]:
        if self.CORS_ORIGINS == "*":
            return ["*"]
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]
    
    def validate_config(self):
        required_vars = {
            "SECRET_KEY": self.SECRET_KEY,
            "MINIO_ENDPOINT": self.MINIO_ENDPOINT,
            "MINIO_ACCESS_KEY": self.MINIO_ACCESS_KEY,
            "MINIO_SECRET_KEY": self.MINIO_SECRET_KEY,
            "CELERY_BROKER_URL": self.CELERY_BROKER_URL,
            "REDIS_URL": self.REDIS_URL,
        }
        
        missing = [k for k, v in required_vars.items() if not v]
        
        if not self.SECRET_KEY:
            if self.DEBUG:
                self.SECRET_KEY = secrets.token_urlsafe(32)
                print("WARNING: Using auto-generated SECRET_KEY. Set SECRET_KEY in production!")
            else:
                raise ValueError("SECRET_KEY must be set in production environment")
        
        if missing and not self.DEBUG:
            print(f"WARNING: Missing environment variables: {', '.join(missing)}")
        
        return True
    
    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_config()
    return settings
