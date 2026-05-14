import os
from typing import Dict, Any, Optional
from app.core.config import BASE_DIR, get_settings
from app.core.logging import logger

# .env 文件路径
ENV_FILE_PATH = os.path.join(BASE_DIR, ".env")

# 配置项映射（前端section.field -> 后端环境变量名）
CONFIG_MAPPING = {
    "app": {
        "debug": "DEBUG",
        "secret_key": "SECRET_KEY",
        "cors_origins": "CORS_ORIGINS",
    },
    "database": {
        "url": "DATABASE_URL",
    },
    "redis": {
        "url": "REDIS_URL",
    },
    "minio": {
        "endpoint": "MINIO_ENDPOINT",
        "access_key": "MINIO_ACCESS_KEY",
        "secret_key": "MINIO_SECRET_KEY",
        "bucket_name": "MINIO_BUCKET_NAME",
        "use_ssl": "MINIO_USE_SSL",
    },
    "celery": {
        "broker_url": "CELERY_BROKER_URL",
        "result_backend": "CELERY_RESULT_BACKEND",
    },
    "upload": {
        "chunk_size": "UPLOAD_CHUNK_SIZE",
        "max_size": "MAX_UPLOAD_SIZE",
    },
    "ffmpeg": {
        "ffmpeg_path": "FFMPEG_PATH",
        "ffprobe_path": "FFPROBE_PATH",
    },
}


def read_env_file() -> Dict[str, str]:
    """读取 .env 文件，返回键值对字典"""
    env_vars = {}
    
    if not os.path.exists(ENV_FILE_PATH):
        logger.warning(f".env file not found at {ENV_FILE_PATH}")
        return env_vars
    
    try:
        with open(ENV_FILE_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                # 跳过空行和注释
                if not line or line.startswith("#"):
                    continue
                # 解析 KEY=VALUE
                if "=" in line:
                    key, value = line.split("=", 1)
                    env_vars[key.strip()] = value.strip()
    except Exception as e:
        logger.error(f"Error reading .env file: {e}")
        raise
    
    return env_vars


def write_env_file(env_vars: Dict[str, str]):
    """写入 .env 文件"""
    try:
        # 读取现有文件内容以保留注释
        existing_lines = []
        if os.path.exists(ENV_FILE_PATH):
            with open(ENV_FILE_PATH, "r", encoding="utf-8") as f:
                existing_lines = f.readlines()
        
        # 构建新的文件内容
        new_lines = []
        updated_keys = set()
        
        # 保留注释和未更改的配置
        for line in existing_lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                new_lines.append(line)
                continue
            
            if "=" in stripped:
                key = stripped.split("=", 1)[0].strip()
                if key in env_vars:
                    new_lines.append(f"{key}={env_vars[key]}\n")
                    updated_keys.add(key)
                else:
                    new_lines.append(line)
        
        # 添加新增的配置项
        for key, value in env_vars.items():
            if key not in updated_keys:
                new_lines.append(f"{key}={value}\n")
        
        # 写入文件
        with open(ENV_FILE_PATH, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
        
        logger.info(f"Updated .env file with {len(env_vars)} variables")
        
    except Exception as e:
        logger.error(f"Error writing .env file: {e}")
        raise


def get_current_config() -> Dict[str, Any]:
    """获取当前系统配置"""
    env_vars = read_env_file()
    settings = get_settings()
    
    # 如果 .env 文件不存在，使用当前 settings 的值
    if not env_vars:
        env_vars = {
            "DEBUG": str(settings.DEBUG),
            "SECRET_KEY": settings.SECRET_KEY or "",
            "CORS_ORIGINS": settings.CORS_ORIGINS,
            "DATABASE_URL": settings.DATABASE_URL,
            "REDIS_URL": settings.REDIS_URL or "",
            "MINIO_ENDPOINT": settings.MINIO_ENDPOINT or "",
            "MINIO_ACCESS_KEY": settings.MINIO_ACCESS_KEY or "",
            "MINIO_SECRET_KEY": settings.MINIO_SECRET_KEY or "",
            "MINIO_BUCKET_NAME": settings.MINIO_BUCKET_NAME,
            "MINIO_USE_SSL": str(settings.MINIO_USE_SSL),
            "CELERY_BROKER_URL": settings.CELERY_BROKER_URL or "",
            "CELERY_RESULT_BACKEND": settings.CELERY_RESULT_BACKEND or "",
            "UPLOAD_CHUNK_SIZE": str(settings.UPLOAD_CHUNK_SIZE),
            "MAX_UPLOAD_SIZE": str(settings.MAX_UPLOAD_SIZE),
            "FFMPEG_PATH": settings.FFMPEG_PATH,
            "FFPROBE_PATH": settings.FFPROBE_PATH,
        }
    
    # 转换字符串值为适当类型
    def parse_value(value: str, default_value: Any) -> Any:
        if isinstance(default_value, bool):
            return value.lower() in ("true", "1", "yes", "on")
        elif isinstance(default_value, int):
            try:
                return int(value)
            except ValueError:
                return default_value
        return value
    
    config = {
        "app": {
            "debug": parse_value(env_vars.get("DEBUG", ""), settings.DEBUG),
            "secret_key": env_vars.get("SECRET_KEY", settings.SECRET_KEY or ""),
            "cors_origins": env_vars.get("CORS_ORIGINS", settings.CORS_ORIGINS),
        },
        "database": {
            "url": env_vars.get("DATABASE_URL", settings.DATABASE_URL),
        },
        "redis": {
            "url": env_vars.get("REDIS_URL", settings.REDIS_URL or ""),
        },
        "minio": {
            "endpoint": env_vars.get("MINIO_ENDPOINT", settings.MINIO_ENDPOINT or ""),
            "access_key": env_vars.get("MINIO_ACCESS_KEY", settings.MINIO_ACCESS_KEY or ""),
            "secret_key": env_vars.get("MINIO_SECRET_KEY", settings.MINIO_SECRET_KEY or ""),
            "bucket_name": env_vars.get("MINIO_BUCKET_NAME", settings.MINIO_BUCKET_NAME),
            "use_ssl": parse_value(env_vars.get("MINIO_USE_SSL", ""), settings.MINIO_USE_SSL),
        },
        "celery": {
            "broker_url": env_vars.get("CELERY_BROKER_URL", settings.CELERY_BROKER_URL or ""),
            "result_backend": env_vars.get("CELERY_RESULT_BACKEND", settings.CELERY_RESULT_BACKEND or ""),
        },
        "upload": {
            "chunk_size": parse_value(env_vars.get("UPLOAD_CHUNK_SIZE", ""), settings.UPLOAD_CHUNK_SIZE),
            "max_size": parse_value(env_vars.get("MAX_UPLOAD_SIZE", ""), settings.MAX_UPLOAD_SIZE),
        },
        "ffmpeg": {
            "ffmpeg_path": env_vars.get("FFMPEG_PATH", settings.FFMPEG_PATH),
            "ffprobe_path": env_vars.get("FFPROBE_PATH", settings.FFPROBE_PATH),
        },
    }
    
    return config


def update_config(section: str, updates: Dict[str, Any]) -> bool:
    """更新指定区块的配置"""
    if section not in CONFIG_MAPPING:
        raise ValueError(f"Unknown config section: {section}")
    
    # 获取当前配置
    env_vars = read_env_file()
    
    # 更新配置项
    for field, value in updates.items():
        if field not in CONFIG_MAPPING[section]:
            raise ValueError(f"Unknown config field: {section}.{field}")
        
        env_var_name = CONFIG_MAPPING[section][field]
        env_vars[env_var_name] = str(value)
    
    # 写入 .env 文件
    write_env_file(env_vars)
    
    return True


def validate_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """验证配置是否完整"""
    errors = {}
    
    # 检查数据库配置
    if not config.get("database", {}).get("url"):
        errors["database.url"] = "数据库URL不能为空"
    
    # 检查 MinIO 配置
    minio_config = config.get("minio", {})
    if not minio_config.get("endpoint"):
        errors["minio.endpoint"] = "MinIO 地址不能为空"
    if not minio_config.get("access_key"):
        errors["minio.access_key"] = "MinIO Access Key 不能为空"
    if not minio_config.get("secret_key"):
        errors["minio.secret_key"] = "MinIO Secret Key 不能为空"
    
    return errors
