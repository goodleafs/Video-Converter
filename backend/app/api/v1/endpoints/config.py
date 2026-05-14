from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Dict, Any

from app.api.deps import get_db, get_current_admin_user
from app.models.models import User
from app.schemas.config import (
    SystemConfig, 
    ConfigResponse, 
    ConnectionTestResponse,
    ConnectionTestResult
)
from app.services import config_service
from app.services.minio_service import minio_service
from app.core.logging import logger
import redis
from sqlalchemy import create_engine, text

router = APIRouter()


@router.get("", response_model=ConfigResponse)
def get_config(
    current_user: User = Depends(get_current_admin_user)
):
    """获取当前系统配置（仅超级管理员）"""
    try:
        config = config_service.get_current_config()
        return ConfigResponse(
            success=True,
            message="配置获取成功",
            config=SystemConfig(**config)
        )
    except Exception as e:
        logger.error(f"Failed to get config: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取配置失败: {str(e)}"
        )


@router.put("", response_model=ConfigResponse)
def update_config(
    section: str,
    updates: Dict[str, Any],
    current_user: User = Depends(get_current_admin_user)
):
    """更新系统配置（仅超级管理员）"""
    try:
        # 验证配置
        config = config_service.get_current_config()
        config[section].update(updates)
        errors = config_service.validate_config(config)
        
        if errors:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"message": "配置验证失败", "errors": errors}
            )
        
        # 更新配置
        config_service.update_config(section, updates)
        
        # 重新加载配置
        config = config_service.get_current_config()
        
        return ConfigResponse(
            success=True,
            message="配置更新成功",
            config=SystemConfig(**config)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update config: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新配置失败: {str(e)}"
        )


@router.post("/test", response_model=ConnectionTestResponse)
def test_connections(
    config: Dict[str, Any],
    current_user: User = Depends(get_current_admin_user)
):
    """测试各项服务连接"""
    results = []
    
    # 测试数据库连接
    db_url = config.get("database", {}).get("url", "")
    if db_url:
        try:
            engine = create_engine(db_url)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            results.append(ConnectionTestResult(
                service="database",
                success=True,
                message="数据库连接成功"
            ))
        except Exception as e:
            results.append(ConnectionTestResult(
                service="database",
                success=False,
                message=f"数据库连接失败: {str(e)}"
            ))
    else:
        results.append(ConnectionTestResult(
            service="database",
            success=False,
            message="数据库URL未配置"
        ))
    
    # 测试 Redis 连接
    redis_url = config.get("redis", {}).get("url", "")
    if redis_url:
        try:
            client = redis.from_url(redis_url)
            client.ping()
            results.append(ConnectionTestResult(
                service="redis",
                success=True,
                message="Redis连接成功"
            ))
        except Exception as e:
            results.append(ConnectionTestResult(
                service="redis",
                success=False,
                message=f"Redis连接失败: {str(e)}"
            ))
    else:
        results.append(ConnectionTestResult(
            service="redis",
            success=False,
            message="Redis URL未配置"
        ))
    
    # 测试 MinIO 连接
    minio_config = config.get("minio", {})
    if minio_config.get("endpoint") and minio_config.get("access_key"):
        try:
            from minio import Minio
            client = Minio(
                minio_config["endpoint"],
                access_key=minio_config["access_key"],
                secret_key=minio_config["secret_key"],
                secure=minio_config.get("use_ssl", False)
            )
            # 测试连接
            client.list_buckets()
            results.append(ConnectionTestResult(
                service="minio",
                success=True,
                message="MinIO连接成功"
            ))
        except Exception as e:
            results.append(ConnectionTestResult(
                service="minio",
                success=False,
                message=f"MinIO连接失败: {str(e)}"
            ))
    else:
        results.append(ConnectionTestResult(
            service="minio",
            success=False,
            message="MinIO配置不完整"
        ))
    
    # 测试 FFmpeg
    ffmpeg_path = config.get("ffmpeg", {}).get("ffmpeg_path", "ffmpeg")
    try:
        import subprocess
        result = subprocess.run([ffmpeg_path, "-version"], capture_output=True, timeout=5)
        if result.returncode == 0:
            results.append(ConnectionTestResult(
                service="ffmpeg",
                success=True,
                message="FFmpeg可用"
            ))
        else:
            results.append(ConnectionTestResult(
                service="ffmpeg",
                success=False,
                message="FFmpeg返回错误"
            ))
    except Exception as e:
        results.append(ConnectionTestResult(
            service="ffmpeg",
            success=False,
            message=f"FFmpeg不可用: {str(e)}"
        ))
    
    all_success = all(r.success for r in results)
    
    return ConnectionTestResponse(
        results=results,
        all_success=all_success
    )
