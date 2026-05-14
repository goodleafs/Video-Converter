from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from typing import List
import uuid
import os
import shutil
import time

from app.api.deps import get_db, get_current_user
from app.models.models import User, Video
from app.schemas.schemas import (
    UploadInitRequest,
    UploadInitResponse,
    UploadCompleteRequest,
    VideoResponse
)
from app.services.minio_service import minio_service
from app.services.ffmpeg_service import ffmpeg_service
from app.utils.file_validator import (
    validate_upload_file, 
    sanitize_filename, 
    validate_path_traversal
)
from app.core.config import get_settings
from app.core.logging import logger

import redis
import json
from typing import Dict, Set

router = APIRouter()
settings = get_settings()

_memory_sessions: Dict[str, dict] = {}
_memory_chunks: Dict[str, Set[int]] = {}

redis_client = None
try:
    if settings.REDIS_URL:
        redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
        redis_client.ping()
        logger.info("Redis connected for upload sessions")
except Exception as e:
    logger.warning(f"Redis not available, using memory storage for upload sessions: {e}")
    redis_client = None

def _get_upload_session(upload_id: str) -> dict:
    if redis_client:
        data = redis_client.get(f"upload_session:{upload_id}")
        if data:
            return json.loads(data)
    return _memory_sessions.get(upload_id, {})

def _set_upload_session(upload_id: str, data: dict, expire: int = 86400):
    if redis_client:
        redis_client.setex(
            f"upload_session:{upload_id}",
            expire,
            json.dumps(data)
        )
    else:
        _memory_sessions[upload_id] = data

def _update_upload_session(upload_id: str, updates: dict):
    session = _get_upload_session(upload_id)
    session.update(updates)
    _set_upload_session(upload_id, session)

def _delete_upload_session(upload_id: str):
    if redis_client:
        redis_client.delete(f"upload_session:{upload_id}")
    elif upload_id in _memory_sessions:
        del _memory_sessions[upload_id]

def _add_received_chunk(upload_id: str, chunk_index: int):
    if redis_client:
        redis_client.sadd(f"upload_chunks:{upload_id}", chunk_index)
    else:
        if upload_id not in _memory_chunks:
            _memory_chunks[upload_id] = set()
        _memory_chunks[upload_id].add(chunk_index)

def _get_received_chunks(upload_id: str) -> set:
    if redis_client:
        chunks = redis_client.smembers(f"upload_chunks:{upload_id}")
        return set(int(c) for c in chunks)
    return _memory_chunks.get(upload_id, set())

def _delete_chunks_record(upload_id: str):
    if redis_client:
        redis_client.delete(f"upload_chunks:{upload_id}")
    elif upload_id in _memory_chunks:
        del _memory_chunks[upload_id]

@router.post("/init")
def init_upload(
    request: UploadInitRequest,
    current_user: User = Depends(get_current_user)
):
    start_time = time.time()
    logger.info(f"[INIT_UPLOAD] Start for user={current_user.username}, filename={request.filename}, size={request.file_size}")
    
    upload_id = str(uuid.uuid4())
    chunk_size = request.chunk_size or settings.UPLOAD_CHUNK_SIZE
    chunks = (request.file_size + chunk_size - 1) // chunk_size
    
    safe_filename = sanitize_filename(request.filename)
    if not safe_filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename"
        )
    
    temp_dir = os.path.join(settings.TEMP_DIR, upload_id)
    os.makedirs(temp_dir, exist_ok=True)
    logger.info(f"[INIT_UPLOAD] Temp dir created in {time.time()-start_time:.3f}s")
    
    session_data = {
        "user_id": current_user.id,
        "filename": safe_filename,
        "file_size": request.file_size,
        "chunk_size": chunk_size,
        "chunks": chunks,
        "temp_dir": temp_dir,
        "storage_folder": request.storage_folder
    }
    _set_upload_session(upload_id, session_data)
    logger.info(f"[INIT_UPLOAD] Session saved in {time.time()-start_time:.3f}s")
    
    logger.info(f"Upload initialized: {upload_id} for user {current_user.username}, total_time={time.time()-start_time:.3f}s")
    
    return UploadInitResponse(
        upload_id=upload_id,
        chunks=chunks,
        chunk_size=chunk_size
    )

@router.post("/chunk")
async def upload_chunk(
    upload_id: str,
    chunk_index: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    start_time = time.time()
    logger.info(f"[CHUNK_UPLOAD] Start upload_id={upload_id}, chunk_index={chunk_index}, user={current_user.username}")
    
    session = _get_upload_session(upload_id)
    logger.info(f"[CHUNK_UPLOAD] Session retrieved in {time.time()-start_time:.3f}s, found={bool(session)}")
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload session not found"
        )
    
    if session.get("user_id") != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized"
        )
    
    chunk_path = os.path.join(session["temp_dir"], f"chunk_{chunk_index}")
    
    with open(chunk_path, "wb") as f:
        content = await file.read()
        f.write(content)
    logger.info(f"[CHUNK_UPLOAD] Chunk written in {time.time()-start_time:.3f}s, size={len(content)}")
    
    _add_received_chunk(upload_id, chunk_index)
    received_chunks = _get_received_chunks(upload_id)
    
    logger.info(f"[CHUNK_UPLOAD] Done chunk={chunk_index} for {upload_id}, total_time={time.time()-start_time:.3f}s")
    
    return {
        "upload_id": upload_id,
        "chunk_index": chunk_index,
        "received": len(received_chunks),
        "total": session["chunks"]
    }

@router.post("/complete", response_model=VideoResponse)
async def complete_upload(
    request: UploadCompleteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    session = _get_upload_session(request.upload_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload session not found"
        )
    
    if session.get("user_id") != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized"
        )
    
    received_chunks = _get_received_chunks(request.upload_id)
    if len(received_chunks) != session["chunks"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Not all chunks uploaded. Missing: {session['chunks'] - len(received_chunks)}"
        )
    
    user_upload_dir = os.path.join(settings.UPLOAD_DIR, current_user.username)
    os.makedirs(user_upload_dir, exist_ok=True)
    
    safe_filename = sanitize_filename(request.filename)
    local_filename = f"{uuid.uuid4()}_{safe_filename}"
    local_file_path = os.path.join(user_upload_dir, local_filename)
    
    temp_dir = session["temp_dir"]
    
    with open(local_file_path, "wb") as outfile:
        for i in range(session["chunks"]):
            chunk_path = os.path.join(temp_dir, f"chunk_{i}")
            with open(chunk_path, "rb") as infile:
                shutil.copyfileobj(infile, outfile)
    
    valid, error = validate_path_traversal(local_file_path, settings.UPLOAD_DIR)
    if not valid:
        shutil.rmtree(temp_dir, ignore_errors=True)
        os.remove(local_file_path)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Security error: {error}"
        )
    
    try:
        video_info = ffmpeg_service.get_video_info(local_file_path)
    except Exception as e:
        logger.error(f"Failed to get video info: {e}")
        video_info = {}
    
    try:
        file_size = os.path.getsize(local_file_path)
        logger.info(f"File saved to local storage, size: {file_size}")
    except Exception as e:
        logger.error(f"Failed to get file size: {e}")
        file_size = 0
    
    shutil.rmtree(temp_dir, ignore_errors=True)
    _delete_upload_session(request.upload_id)
    _delete_chunks_record(request.upload_id)
    
    video = Video(
        user_id=current_user.id,
        original_name=safe_filename,
        storage_key=local_file_path,
        file_size=file_size,
        duration=video_info.get("duration"),
        width=video_info.get("width"),
        height=video_info.get("height"),
        codec=video_info.get("codec"),
        status="pending",
        storage_folder=session.get("storage_folder")
    )
    
    db.add(video)
    db.commit()
    db.refresh(video)
    
    logger.info(f"Video created: {video.id} for user {current_user.username}")
    
    return video

@router.post("/simple")
async def simple_upload(
    file: UploadFile = File(...),
    storage_folder: str = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    start_time = time.time()
    logger.info(f"[SIMPLE_UPLOAD] Start for user={current_user.username}, filename={file.filename}")
    
    valid, file_type_or_error = await validate_upload_file(file)
    logger.info(f"[SIMPLE_UPLOAD] Validation done in {time.time()-start_time:.3f}s")
    if not valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=file_type_or_error
        )
    
    MAX_SIMPLE_UPLOAD = 100 * 1024 * 1024
    
    content = await file.read()
    logger.info(f"[SIMPLE_UPLOAD] File read done in {time.time()-start_time:.3f}s, size={len(content)}")
    if len(content) > MAX_SIMPLE_UPLOAD:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large for simple upload (max {MAX_SIMPLE_UPLOAD // 1024 // 1024}MB). Use chunked upload instead."
        )
    
    if len(content) > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File too large"
        )
    
    user_upload_dir = os.path.join(settings.UPLOAD_DIR, current_user.username)
    os.makedirs(user_upload_dir, exist_ok=True)
    
    safe_filename = sanitize_filename(file.filename)
    local_filename = f"{uuid.uuid4()}_{safe_filename}"
    local_file_path = os.path.join(user_upload_dir, local_filename)
    
    with open(local_file_path, "wb") as f:
        f.write(content)
    logger.info(f"[SIMPLE_UPLOAD] File written in {time.time()-start_time:.3f}s")
    
    valid, error = validate_path_traversal(local_file_path, settings.UPLOAD_DIR)
    if not valid:
        os.remove(local_file_path)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Security error: {error}"
        )
    
    try:
        video_info = ffmpeg_service.get_video_info(local_file_path)
        logger.info(f"[SIMPLE_UPLOAD] ffmpeg info in {time.time()-start_time:.3f}s")
    except Exception as e:
        logger.error(f"Failed to get video info: {e}")
        video_info = {}
    
    video = Video(
        user_id=current_user.id,
        original_name=safe_filename,
        storage_key=local_file_path,
        file_size=len(content),
        duration=video_info.get("duration"),
        width=video_info.get("width"),
        height=video_info.get("height"),
        codec=video_info.get("codec"),
        status="pending",
        storage_folder=storage_folder
    )
    
    db.add(video)
    db.commit()
    db.refresh(video)
    logger.info(f"[SIMPLE_UPLOAD] DB commit in {time.time()-start_time:.3f}s")
    
    logger.info(f"Video uploaded: {video.id} for user {current_user.username}, total_time={time.time()-start_time:.3f}s")
    
    return video
