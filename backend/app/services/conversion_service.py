import os
import uuid
import shutil
from datetime import datetime
from typing import Tuple, Optional
from sqlalchemy.orm import Session
from app.models.models import Video, ConversionTask
from app.services.minio_service import minio_service
from app.services.ffmpeg_service import ffmpeg_service
from app.core.config import get_settings
from app.core.logging import logger

settings = get_settings()


def get_task_and_video(db: Session, task_id: int) -> Tuple[Optional[ConversionTask], Optional[Video]]:
    task = db.query(ConversionTask).filter(ConversionTask.id == task_id).first()
    if not task:
        logger.error(f"Task not found: {task_id}")
        return None, None
    
    video = db.query(Video).filter(Video.id == task.video_id).first()
    if not video:
        logger.error(f"Video not found: {task.video_id}")
        return task, None
    
    return task, video


def validate_source_file(video: Video) -> Tuple[bool, str]:
    local_input_path = video.storage_key
    if not os.path.exists(local_input_path):
        error_msg = f"Source file not found: {local_input_path}"
        logger.error(error_msg)
        return False, error_msg
    return True, ""


def prepare_temp_directory(task_id: int, output_format: str = "mp4") -> Tuple[str, str, str, str]:
    temp_dir = os.path.join(settings.TEMP_DIR, str(task_id))
    os.makedirs(temp_dir, exist_ok=True)
    
    input_path = os.path.join(temp_dir, "input.tmp")
    output_path = os.path.join(temp_dir, f"output.{output_format}")
    thumbnail_path = os.path.join(temp_dir, "thumbnail.jpg")
    
    return temp_dir, input_path, output_path, thumbnail_path


def copy_source_to_temp(local_input_path: str, temp_input_path: str, video_ext: str) -> bool:
    try:
        temp_input_with_ext = temp_input_path + video_ext
        shutil.copy2(local_input_path, temp_input_with_ext)
        logger.info(f"Copied video from {local_input_path} to temp directory")
        return True
    except Exception as e:
        logger.error(f"Failed to copy video: {e}")
        return False


def convert_video_process(
    task: ConversionTask,
    video: Video,
    input_path: str,
    output_path: str,
    db: Session
) -> Tuple[bool, str]:
    try:
        success = ffmpeg_service.convert_video(
            input_path=input_path,
            output_path=output_path,
            output_format=task.output_format,
            video_codec=task.video_codec,
            audio_codec=task.audio_codec,
            resolution=task.resolution,
            bitrate=task.bitrate
        )
        
        if not success:
            return False, "FFmpeg conversion failed"
        
        return True, ""
    except Exception as e:
        logger.error(f"FFmpeg conversion failed: {e}")
        return False, str(e)


def generate_thumbnail_process(output_path: str, thumbnail_path: str) -> bool:
    try:
        ffmpeg_service.generate_thumbnail(
            video_path=output_path,
            output_path=thumbnail_path
        )
        logger.info(f"Thumbnail generated")
        return True
    except Exception as e:
        logger.warning(f"Failed to generate thumbnail: {e}")
        return False


def upload_to_storage(
    video: Video,
    task: ConversionTask,
    output_path: str,
    thumbnail_path: str,
    db: Session
) -> Tuple[bool, str]:
    try:
        output_filename = f"{uuid.uuid4()}.{task.output_format}"
        folder = video.storage_folder or "converted"
        username = video.user.username if video.user else str(video.user_id)
        local_output_path = os.path.join(
            settings.UPLOAD_DIR, username, folder, output_filename
        )
        os.makedirs(os.path.dirname(local_output_path), exist_ok=True)
        
        shutil.copy2(output_path, local_output_path)
        logger.info(f"Converted video saved to local storage: {local_output_path}")
        
        # output_url 始终使用 MinIO 风格的键:
        # "username/folder/filename.mp4"
        # 本地路径可通过 UPLOAD_DIR + output_url 重建
        output_key = f"{username}/{folder}/{output_filename}"
        
        thumbnail_local_path = None
        thumbnail_filename = None
        if os.path.exists(thumbnail_path):
            thumbnail_dir = os.path.join(settings.UPLOAD_DIR, username, folder, "thumbnails")
            os.makedirs(thumbnail_dir, exist_ok=True)
            thumbnail_filename = f"{uuid.uuid4()}.jpg"
            thumbnail_local_path = os.path.join(thumbnail_dir, thumbnail_filename)
            shutil.copy2(thumbnail_path, thumbnail_local_path)
            video.thumbnail_url = thumbnail_local_path
            logger.info(f"Thumbnail saved to local storage")
        
        # 始终记录 MinIO 风格键（即使 MinIO 不可用，也用于本地路径解析）
        video.output_storage_key = output_key
        
        if minio_service.client:
            try:
                minio_service.upload_file(output_key, local_output_path)
                logger.info(f"Converted video uploaded to MinIO: {output_key}")
                
                if thumbnail_local_path and thumbnail_filename:
                    thumbnail_key = f"{username}/{folder}/thumbnails/{thumbnail_filename}"
                    minio_service.upload_file(thumbnail_key, thumbnail_local_path)
                    video.thumbnail_storage_key = thumbnail_key
                    logger.info(f"Thumbnail uploaded to MinIO: {thumbnail_key}")
            except Exception as e:
                logger.warning(f"MinIO upload failed, using local storage only: {e}")
        
        return True, output_key
    except Exception as e:
        logger.error(f"Failed to save converted video: {e}")
        return False, str(e)


def update_task_status(
    db: Session,
    task: ConversionTask,
    video: Video,
    status: str,
    progress: int = 0,
    error_log: str = None,
    output_key: str = None
):
    task.status = status
    task.progress = progress
    video.status = status
    video.progress = progress
    
    if error_log:
        task.error_log = error_log
        video.error_message = error_log
    
    if status == "completed" and output_key:
        task.end_time = datetime.utcnow()
        video.output_format = task.output_format
        
        # 同步转码分辨率到 video 记录，使视频管理页面正确显示
        RESOLUTION_MAP = {
            '360p': (640, 360),
            '480p': (854, 480),
            '720p': (1280, 720),
            '1080p': (1920, 1080),
            '1440p': (2560, 1440),
            '2160p': (3840, 2160),
        }
        if task.resolution and task.resolution in RESOLUTION_MAP:
            video.width, video.height = RESOLUTION_MAP[task.resolution]
        
        # output_storage_key: MinIO 风格键 (用于本地路径解析和 MinIO 操作)
        video.output_storage_key = output_key
        
        # output_url: 完整可播放 URL
        if minio_service.client:
            try:
                video.output_url = minio_service.get_presigned_url(output_key, expiry=3600)
            except Exception as e:
                logger.warning(f"Failed to generate presigned URL, using stream URL: {e}")
        
        if not video.output_url:
            video.output_url = f"/api/v1/videos/{video.id}/stream"
    
    if status == "processing":
        task.start_time = datetime.utcnow()
    
    db.commit()


def cleanup_temp_files(temp_dir: str):
    if temp_dir and os.path.exists(temp_dir):
        try:
            shutil.rmtree(temp_dir, ignore_errors=True)
            logger.info(f"Cleaned up temp directory: {temp_dir}")
        except Exception as e:
            logger.error(f"Failed to cleanup temp files: {e}")


def execute_conversion(db: Session, task_id: int) -> bool:
    temp_dir = None
    
    try:
        task, video = get_task_and_video(db, task_id)
        if not task or not video:
            return False
        
        valid, error = validate_source_file(video)
        if not valid:
            update_task_status(db, task, video, "failed", error_log=error)
            return False
        
        update_task_status(db, task, video, "processing", progress=10)
        
        video_ext = os.path.splitext(video.original_name)[1]
        
        temp_dir, input_path, output_path, thumbnail_path = prepare_temp_directory(task_id, task.output_format)
        
        update_task_status(db, task, video, "processing", progress=20)
        
        if not copy_source_to_temp(video.storage_key, input_path, video_ext):
            update_task_status(db, task, video, "failed", error_log="Failed to copy source file")
            return False
        
        update_task_status(db, task, video, "processing", progress=30)
        
        input_with_ext = input_path + video_ext
        success, error = convert_video_process(task, video, input_with_ext, output_path, db)
        if not success:
            update_task_status(db, task, video, "failed", error_log=error)
            return False
        
        update_task_status(db, task, video, "processing", progress=80)
        
        generate_thumbnail_process(output_path, thumbnail_path)
        
        update_task_status(db, task, video, "processing", progress=90)
        
        success, result = upload_to_storage(video, task, output_path, thumbnail_path, db)
        if not success:
            update_task_status(db, task, video, "failed", error_log=result)
            return False
        
        update_task_status(db, task, video, "completed", progress=100, output_key=result)
        
        logger.info(f"Video conversion completed successfully: {video.id}")
        return True
        
    except Exception as e:
        logger.error(f"Task error: {e}")
        if 'task' in locals() and 'video' in locals():
            update_task_status(db, task, video, "failed", error_log=str(e))
        return False
        
    finally:
        cleanup_temp_files(temp_dir)