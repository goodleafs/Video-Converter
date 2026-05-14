from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session
from typing import List, Optional
from sqlalchemy import desc, asc
import os
import stat

from app.api.deps import get_db, get_current_user, get_current_user_for_stream
from app.models.models import User, Video, Folder
from app.schemas.schemas import (
    VideoResponse, 
    VideoListResponse, 
    VideoUpdate,
    PaginationParams,
    FilterParams
)
from app.services.minio_service import minio_service
from app.core.logging import logger
from app.core.config import get_settings

settings = get_settings()
router = APIRouter()


def _resolve_video_path(video: Video) -> str:
    """解析视频文件的本地路径。
    
    使用 output_storage_key（MinIO 风格键: username/converted/filename.mp4）
    通过 UPLOAD_DIR 重建本地路径；若无则回退到原始上传路径 storage_key。
    """
    key = video.output_storage_key or video.output_url
    if key:
        # 如果 output_url 已包含完整 URL，提取键部分
        # 例如 "http://minio:9000/videos/admin/converted/uuid.mp4?..." → "admin/converted/uuid.mp4"
        if key.startswith(('http://', 'https://', '/')):
            # 是 URL，无法推导本地路径
            pass
        else:
            local_path = os.path.join(
                settings.UPLOAD_DIR,
                key.replace('/', os.sep)
            )
            if os.path.exists(local_path):
                return local_path
    
    if video.storage_key and os.path.exists(video.storage_key):
        return video.storage_key
    
    return None

@router.get("", response_model=VideoListResponse)
def get_videos(
    pagination: PaginationParams = Depends(),
    filters: FilterParams = Depends(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取视频列表"""
    query = db.query(Video).filter(Video.user_id == current_user.id)
    
    # 应用过滤条件
    if filters.status:
        query = query.filter(Video.status == filters.status)
    
    if filters.search:
        query = query.filter(Video.original_name.ilike(f"%{filters.search}%"))
    
    if filters.folder_id:
        folder = db.query(Folder).filter(
            Folder.id == filters.folder_id,
            Folder.user_id == current_user.id
        ).first()
        if folder:
            query = query.filter(Video.folders.contains(folder))
    
    # 排序
    sort_column = getattr(Video, filters.sort_by, Video.created_at)
    if filters.sort_order == "desc":
        query = query.order_by(desc(sort_column))
    else:
        query = query.order_by(asc(sort_column))
    
    # 分页
    total = query.count()
    videos = query.offset((pagination.page - 1) * pagination.page_size)\
                   .limit(pagination.page_size)\
                   .all()
    
    return {
        "items": videos,
        "total": total,
        "page": pagination.page,
        "page_size": pagination.page_size
    }

@router.get("/{video_id}", response_model=VideoResponse)
def get_video(
    video_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取视频详情"""
    video = db.query(Video).filter(
        Video.id == video_id,
        Video.user_id == current_user.id
    ).first()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )
    
    return video

@router.put("/{video_id}", response_model=VideoResponse)
def update_video(
    video_id: int,
    video_update: VideoUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """更新视频信息（重命名等）"""
    video = db.query(Video).filter(
        Video.id == video_id,
        Video.user_id == current_user.id
    ).first()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )
    
    # 更新字段
    if video_update.original_name:
        video.original_name = video_update.original_name
    
    db.commit()
    db.refresh(video)
    
    logger.info(f"Video updated: {video.id} by user {current_user.username}")
    return video

@router.delete("/{video_id}")
def delete_video(
    video_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """删除视频"""
    video = db.query(Video).filter(
        Video.id == video_id,
        Video.user_id == current_user.id
    ).first()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )
    
    # 删除本地原始视频文件
    if video.storage_key and os.path.exists(video.storage_key):
        try:
            os.remove(video.storage_key)
            logger.info(f"Deleted local source file: {video.storage_key}")
        except Exception as e:
            logger.error(f"Failed to delete local source file {video.storage_key}: {e}")
    
    # 删除本地转码后的视频文件
    converted_local = _resolve_video_path(video)
    if converted_local:
        try:
            os.remove(converted_local)
            logger.info(f"Deleted local converted file: {converted_local}")
        except Exception as e:
            logger.error(f"Failed to delete local converted file: {e}")
    
    # 删除 MinIO 上的转码视频
    if video.output_storage_key and minio_service.client:
        try:
            minio_service.delete_object(video.output_storage_key)
            logger.info(f"Deleted output file from MinIO: {video.output_storage_key}")
        except Exception as e:
            logger.error(f"Failed to delete output file from MinIO: {e}")
    
    # 删除本地缩略图文件
    thumb_key = video.thumbnail_storage_key or video.thumbnail_url
    if thumb_key:
        # thumbnail_url 可能是本地路径或 MinIO 键，尝试本地删除
        local_thumb = thumb_key
        if not os.path.isabs(thumb_key):
            # 可能是相对路径/键，加上 uploads 前缀
            local_thumb = os.path.join(settings.UPLOAD_DIR, thumb_key.replace('/', os.sep))
        if os.path.exists(local_thumb):
            try:
                os.remove(local_thumb)
                logger.info(f"Deleted local thumbnail file: {local_thumb}")
            except Exception as e:
                logger.error(f"Failed to delete local thumbnail: {e}")
    
    # 删除 MinIO 上的缩略图
    if video.thumbnail_storage_key and minio_service.client:
        try:
            minio_service.delete_object(video.thumbnail_storage_key)
            logger.info(f"Deleted thumbnail from MinIO: {video.thumbnail_storage_key}")
        except Exception as e:
            logger.error(f"Failed to delete thumbnail from MinIO: {e}")
    
    db.delete(video)
    db.commit()
    
    logger.info(f"Video deleted: {video_id} by user {current_user.username}")
    return {"message": "Video deleted successfully"}

@router.get("/{video_id}/download")
def download_video(
    video_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取视频下载链接"""
    video = db.query(Video).filter(
        Video.id == video_id,
        Video.user_id == current_user.id
    ).first()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )
    
    if video.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Video conversion not completed"
        )
    
    local_path = _resolve_video_path(video)
    if local_path:
        return FileResponse(
            path=local_path,
            filename=video.original_name,
            media_type="application/octet-stream"
        )
    
    if video.output_storage_key and minio_service.client:
        try:
            download_url = minio_service.get_presigned_url(
                video.output_storage_key,
                expiry=3600,
                for_download=True
            )
            return {"download_url": download_url, "filename": video.original_name}
        except Exception as e:
            logger.error(f"Failed to generate download URL: {e}")
    
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Video file not found"
    )

@router.get("/{video_id}/stream")
def stream_video(
    video_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_for_stream)
):
    """流式传输视频文件（支持 HTTP Range，用于本地文件播放）"""
    video = db.query(Video).filter(
        Video.id == video_id,
        Video.user_id == current_user.id
    ).first()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )
    
    file_path = _resolve_video_path(video)
    if not file_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video file not found on local storage"
        )
    
    media_type = "video/mp4"
    if video.output_format:
        media_type = f"video/{video.output_format}"
    elif video.storage_key:
        ext = os.path.splitext(video.storage_key)[1].lower()
        type_map = {'.mp4': 'video/mp4', '.webm': 'video/webm', '.mov': 'video/quicktime',
                     '.avi': 'video/x-msvideo', '.mkv': 'video/x-matroska'}
        media_type = type_map.get(ext, 'video/mp4')
    
    file_size = os.path.getsize(file_path)
    range_header = request.headers.get("range")
    
    if range_header:
        # 解析 Range: bytes=start-end
        try:
            range_value = range_header.replace("bytes=", "")
            start_str, end_str = range_value.split("-")
            start = int(start_str) if start_str else 0
            end = int(end_str) if end_str else file_size - 1
            
            if start >= file_size or end >= file_size:
                raise HTTPException(
                    status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE,
                    headers={"Content-Range": f"bytes */{file_size}"}
                )
            
            length = end - start + 1
            
            def range_generator():
                with open(file_path, "rb") as f:
                    f.seek(start)
                    remaining = length
                    while remaining > 0:
                        chunk_size = min(8192, remaining)
                        data = f.read(chunk_size)
                        if not data:
                            break
                        remaining -= len(data)
                        yield data
            
            return StreamingResponse(
                range_generator(),
                status_code=status.HTTP_206_PARTIAL_CONTENT,
                media_type=media_type,
                headers={
                    "Content-Range": f"bytes {start}-{end}/{file_size}",
                    "Accept-Ranges": "bytes",
                    "Content-Length": str(length),
                    "Cache-Control": "public, max-age=3600",
                }
            )
        except Exception as e:
            logger.error(f"Range request parse error: {e}")
            # 回退到完整文件
    
    # 无 Range 请求，返回完整文件
    return FileResponse(
        path=file_path,
        media_type=media_type,
        headers={
            "Accept-Ranges": "bytes",
            "Cache-Control": "public, max-age=3600",
        }
    )


@router.get("/{video_id}/play")
def play_video(
    video_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取视频播放链接（始终返回JSON，前端用play_url设置播放器源）"""
    video = db.query(Video).filter(
        Video.id == video_id,
        Video.user_id == current_user.id
    ).first()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )
    
    logger.info(f"[PLAY] video_id={video_id}, status={video.status}, user={current_user.username}")
    logger.info(f"[PLAY] output_storage_key={video.output_storage_key}, storage_key={video.storage_key}")
    
    if video.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Video conversion not completed"
        )
    
    # 从当前请求提取 JWT token，用于需要认证的流式 URL
    auth_header = request.headers.get("authorization", "")
    token_param = ""
    if auth_header.startswith("Bearer "):
        token_param = f"?token={auth_header[7:]}"
    
    # 优先使用数据库中记录的 output_url（转码时已设置）
    if video.output_url:
        logger.info(f"[PLAY] Using output_url from DB: {video.output_url[:80]}...")
        # 如果是相对路径（如 /api/v1/videos/2/stream），需要附加 token
        if video.output_url.startswith("/"):
            return {
                "play_url": f"{video.output_url}{token_param}",
                "type": video.output_format or "mp4"
            }
        # 如果是完整的 MinIO 预签名 URL，直接使用
        return {"play_url": video.output_url, "type": video.output_format or "mp4"}
    
    # 回退：尝试解析本地文件路径
    local_path = _resolve_video_path(video)
    logger.info(f"[PLAY] Resolved local_path={local_path}")
    if local_path:
        return {
            "play_url": f"/api/v1/videos/{video_id}/stream{token_param}",
            "type": video.output_format or "mp4"
        }
    
    # 最后尝试实时生成 MinIO 预签名 URL
    if video.output_storage_key and minio_service.client:
        try:
            play_url = minio_service.get_presigned_url(video.output_storage_key, expiry=3600)
            logger.info(f"[PLAY] Generated MinIO URL: {play_url[:80]}...")
            return {"play_url": play_url, "type": video.output_format or "mp4"}
        except Exception as e:
            logger.error(f"Failed to generate play URL: {e}")
    
    logger.error(f"[PLAY] No playable source found for video {video_id}")
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Video file not found"
    )
