from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime
import threading

from app.api.deps import get_db, get_current_user
from app.db.session import SessionLocal
from app.models.models import User, Video, ConversionTask
from app.schemas.schemas import (
    ConversionTaskResponse,
    ConversionRequest,
    PaginationParams,
    FilterParams
)
from app.celery_worker.tasks import convert_video_task
from app.celery_worker.celery_app import is_redis_available
from app.core.logging import logger

router = APIRouter()

@router.post("/convert")
def create_conversion_task(
    request: ConversionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """创建转码任务"""
    # 检查视频是否存在且属于当前用户
    video = db.query(Video).filter(
        Video.id == request.video_id,
        Video.user_id == current_user.id
    ).first()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )
    
    # 创建转码任务记录
    task = ConversionTask(
        video_id=video.id,
        output_format=request.output_format,
        video_codec=request.video_codec,
        audio_codec=request.audio_codec,
        resolution=request.resolution,
        bitrate=request.bitrate,
        status="pending"
    )
    
    db.add(task)
    db.commit()
    db.refresh(task)
    
    # 任务已创建到数据库，后续任何错误都应返回 task_id
    # 后台线程会接管实际的转码工作
    try:
        use_celery = False
        
        if use_celery:
            try:
                celery_task = convert_video_task.delay(task.id)
                task.celery_task_id = celery_task.id
                db.commit()
                logger.info(f"Conversion task created: {task.id} for video {video.id}")
                return {
                    "message": "Conversion task created successfully",
                    "task_id": task.id,
                    "celery_task_id": celery_task.id
                }
            except Exception as e:
                logger.warning(f"Celery error: {e}, falling back to sync mode")
        
        logger.info(f"Using synchronous conversion for task {task.id}")
        
        from app.celery_worker.tasks import convert_video_sync
        
        try:
            task.status = "processing"
            db.commit()
        except Exception as e:
            logger.warning(f"Failed to update task status to processing (task already created): {e}")
            db.rollback()
        
        def run_conversion():
            db_thread = SessionLocal()
            try:
                logger.info(f"[Background Thread] Starting conversion for task {task.id}")
                convert_video_sync(task.id)
                logger.info(f"[Background Thread] Conversion completed for task {task.id}")
            except Exception as thread_error:
                logger.error(f"[Background Thread] Conversion failed: {thread_error}")
                try:
                    task_thread = db_thread.query(ConversionTask).filter(ConversionTask.id == task.id).first()
                    if task_thread:
                        task_thread.status = "failed"
                        task_thread.error_log = str(thread_error)
                        db_thread.commit()
                        logger.info(f"[Background Thread] Updated task {task.id} status to failed")
                except Exception as db_error:
                    logger.error(f"[Background Thread] Failed to update task status: {db_error}")
            finally:
                db_thread.close()
        
        conversion_thread = threading.Thread(target=run_conversion)
        conversion_thread.daemon = True
        conversion_thread.start()
        
        logger.info(f"Started background conversion for task {task.id}")
    except Exception as e:
        logger.error(f"Background setup failed but task {task.id} was already created: {e}")
    
    return {
        "message": "Conversion started in background",
        "task_id": task.id
    }

@router.get("", response_model=list[ConversionTaskResponse])
def get_conversion_tasks(
    pagination: PaginationParams = Depends(),
    filters: FilterParams = Depends(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取转码任务列表"""
    query = db.query(ConversionTask).join(Video).filter(Video.user_id == current_user.id)
    
    # 过滤
    if filters.status:
        query = query.filter(ConversionTask.status == filters.status)
    
    # 排序
    from sqlalchemy import desc
    query = query.order_by(desc(ConversionTask.created_at))
    
    # 分页
    tasks = query.offset((pagination.page - 1) * pagination.page_size)\
                 .limit(pagination.page_size)\
                 .all()
    
    return tasks

@router.get("/{task_id}", response_model=ConversionTaskResponse)
def get_conversion_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取转码任务详情"""
    task = db.query(ConversionTask).join(Video).filter(
        ConversionTask.id == task_id,
        Video.user_id == current_user.id
    ).first()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    return task

@router.post("/{task_id}/cancel")
def cancel_conversion_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """取消转码任务"""
    task = db.query(ConversionTask).join(Video).filter(
        ConversionTask.id == task_id,
        Video.user_id == current_user.id
    ).first()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    if task.status not in ["pending", "processing"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Task cannot be cancelled"
        )
    
    # 取消Celery任务
    if task.celery_task_id:
        from app.celery_worker.celery_app import celery_app
        celery_app.control.revoke(task.celery_task_id, terminate=True)
    
    # 更新状态
    task.status = "cancelled"
    task.end_time = datetime.utcnow()
    
    # 更新视频状态
    video = db.query(Video).filter(Video.id == task.video_id).first()
    if video and video.status == "processing":
        video.status = "failed"
    
    db.commit()
    
    logger.info(f"Conversion task cancelled: {task_id}")
    
    return {"message": "Task cancelled successfully"}

@router.delete("/{task_id}")
def delete_conversion_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """删除转码任务记录"""
    task = db.query(ConversionTask).join(Video).filter(
        ConversionTask.id == task_id,
        Video.user_id == current_user.id
    ).first()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    # 如果任务还在进行中，先取消
    if task.status in ["pending", "processing"] and task.celery_task_id:
        from app.celery_worker.celery_app import celery_app
        celery_app.control.revoke(task.celery_task_id, terminate=True)
    
    db.delete(task)
    db.commit()
    
    logger.info(f"Conversion task deleted: {task_id}")
    
    return {"message": "Task deleted successfully"}
