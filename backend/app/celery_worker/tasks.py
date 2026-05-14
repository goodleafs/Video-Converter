import os
import uuid
from datetime import datetime
from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from app.celery_worker.celery_app import celery_app
from app.db.session import SessionLocal
from app.models.models import Video, ConversionTask
from app.services.minio_service import minio_service
from app.services.ffmpeg_service import ffmpeg_service
from app.services.conversion_service import execute_conversion
from app.core.config import get_settings
from app.core.logging import logger

settings = get_settings()


def convert_video_sync(task_id: int):
    db = SessionLocal()
    try:
        return execute_conversion(db, task_id)
    finally:
        db.close()


@celery_app.task(bind=True, max_retries=3)
def convert_video_task(self, task_id: int):
    db = SessionLocal()
    temp_dir = None
    
    try:
        task = db.query(ConversionTask).filter(ConversionTask.id == task_id).first()
        if not task:
            logger.error(f"Task not found: {task_id}")
            return
        
        video = db.query(Video).filter(Video.id == task.video_id).first()
        if not video:
            logger.error(f"Video not found: {task.video_id}")
            return
        
        local_input_path = video.storage_key
        if not os.path.exists(local_input_path):
            logger.error(f"Local video file not found: {local_input_path}")
            task.status = "failed"
            task.error_log = f"Source file not found: {local_input_path}"
            video.status = "failed"
            db.commit()
            return
        
        task.status = "processing"
        task.start_time = datetime.utcnow()
        task.celery_task_id = self.request.id
        video.status = "processing"
        db.commit()
        
        temp_dir = os.path.join(settings.TEMP_DIR, str(task_id))
        os.makedirs(temp_dir, exist_ok=True)
        
        input_path = os.path.join(temp_dir, "input" + os.path.splitext(video.original_name)[1])
        output_path = os.path.join(temp_dir, f"output.{task.output_format}")
        thumbnail_path = os.path.join(temp_dir, "thumbnail.jpg")
        
        try:
            import shutil
            shutil.copy2(local_input_path, input_path)
            logger.info(f"Copied video from {local_input_path} to {input_path}")
        except Exception as e:
            logger.error(f"Failed to copy video: {e}")
            task.status = "failed"
            task.error_log = f"Copy failed: {str(e)}"
            video.status = "failed"
            db.commit()
            return
        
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
                raise Exception("FFmpeg conversion failed")
            
            task.progress = 80
            db.commit()
            
            ffmpeg_service.generate_thumbnail(
                video_path=output_path,
                output_path=thumbnail_path
            )
            
            folder = video.storage_folder or "converted"
            username = video.user.username if video.user else str(video.user_id)
            output_key = f"{username}/{folder}/{uuid.uuid4()}.{task.output_format}"
            minio_service.upload_file(output_key, output_path)
            
            thumbnail_key = f"{username}/{folder}/thumbnails/{uuid.uuid4()}.jpg"
            if os.path.exists(thumbnail_path):
                minio_service.upload_file(thumbnail_key, thumbnail_path)
                video.thumbnail_url = minio_service.get_presigned_url(thumbnail_key)
            
            video.status = "completed"
            video.output_format = task.output_format
            # 同步转码分辨率到 video 记录
            RESOLUTION_MAP = {
                '360p': (640, 360), '480p': (854, 480), '720p': (1280, 720),
                '1080p': (1920, 1080), '1440p': (2560, 1440), '2160p': (3840, 2160),
            }
            if task.resolution and task.resolution in RESOLUTION_MAP:
                video.width, video.height = RESOLUTION_MAP[task.resolution]
            # output_storage_key: MinIO 风格键 (用于本地路径解析和 MinIO 操作)
            video.output_storage_key = output_key
            # output_url: 完整可播放 URL
            video.output_url = minio_service.get_presigned_url(output_key, expiry=3600)
            if not video.output_url:
                video.output_url = f"/api/v1/videos/{video.id}/stream"
            video.progress = 100
            
            task.status = "completed"
            task.progress = 100
            task.end_time = datetime.utcnow()
            
            db.commit()
            logger.info(f"Video conversion completed: {video.id}")
            
        except SoftTimeLimitExceeded:
            logger.error(f"Task {task_id} exceeded time limit")
            task.status = "failed"
            task.error_log = "Task exceeded time limit"
            video.status = "failed"
            db.commit()
            raise
        except Exception as e:
            logger.error(f"Conversion failed: {e}")
            task.status = "failed"
            task.error_log = str(e)
            video.status = "failed"
            db.commit()
            
            raise self.retry(exc=e, countdown=60)
            
    except Exception as e:
        logger.error(f"Task error: {e}")
        raise
        
    finally:
        try:
            import shutil
            if temp_dir and os.path.exists(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)
        except Exception as e:
            logger.error(f"Failed to cleanup temp files: {e}")
        
        db.close()


@celery_app.task
def cleanup_old_files():
    logger.info("Cleanup task executed")