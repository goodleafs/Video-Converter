from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from typing import List

from app.api.deps import get_current_user
from app.models.models import User
from app.services.minio_service import minio_service
from app.core.config import get_settings
from app.core.logging import logger

settings = get_settings()
router = APIRouter()


class FolderCreate(BaseModel):
    name: str


class FolderItem(BaseModel):
    name: str


class FolderListResponse(BaseModel):
    folders: List[FolderItem]
    minio_available: bool


@router.get("/folders", response_model=FolderListResponse)
def list_folders(current_user: User = Depends(get_current_user)):
    """列出当前用户在 MinIO 上的存储文件夹。
    
    实际是列出 users/{username}/ 下的公共前缀（文件夹）。
    """
    if not minio_service.client:
        return FolderListResponse(folders=[], minio_available=False)
    
    prefix = f"{current_user.username}/"
    raw_folders = minio_service.list_folders(prefix)
    folders = [FolderItem(name=f) for f in raw_folders]
    
    return FolderListResponse(folders=folders, minio_available=True)


@router.post("/folders")
def create_folder(
    body: FolderCreate,
    current_user: User = Depends(get_current_user)
):
    """在 MinIO 上创建存储文件夹。"""
    import re
    if not re.match(r'^[a-zA-Z0-9_\-\u4e00-\u9fff/]+$', body.name):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="文件夹名称只支持中文、字母、数字、下划线、连字符和斜杠"
        )
    
    if not minio_service.client:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MinIO 服务不可用"
        )
    
    folder_path = f"{current_user.username}/{body.name}"
    success = minio_service.create_folder(folder_path)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="创建文件夹失败"
        )
    
    logger.info(f"Folder created: {folder_path} by user {current_user.username}")
    return {"message": "文件夹创建成功", "folder": body.name}
