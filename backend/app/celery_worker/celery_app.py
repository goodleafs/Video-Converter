from celery import Celery
from app.core.config import get_settings
import socket

settings = get_settings()

def is_redis_available():
    """检查 Redis 是否可用"""
    try:
        # 解析 Redis URL
        # redis://localhost:6379/0
        redis_url = settings.CELERY_BROKER_URL
        if redis_url.startswith('redis://'):
            parts = redis_url.replace('redis://', '').split('/')[0].split(':')
            host = parts[0]
            port = int(parts[1]) if len(parts) > 1 else 6379
            
            # 尝试连接 Redis
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(2)  # 2秒超时
            result = sock.connect_ex((host, port))
            sock.close()
            return result == 0
    except Exception:
        pass
    return False

celery_app = Celery(
    "video_converter",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.celery_worker.tasks"]
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1小时超时
    task_soft_time_limit=3300,  # 55分钟软超时
    worker_prefetch_multiplier=1,  # 每次只取一个任务
    # Redis连接配置 - 快速失败
    broker_connection_timeout=3,  # 3秒连接超时
    broker_connection_retry=False,  # 不重试
    broker_connection_max_retries=0,  # 最大重试次数为0
)
