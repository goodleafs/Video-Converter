from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime

# ==================== 用户相关 Schema ====================

class UserBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr

class UserCreate(UserBase):
    password: str = Field(..., min_length=6, max_length=100)

class UserUpdate(BaseModel):
    username: Optional[str] = Field(None, min_length=3, max_length=50)
    email: Optional[EmailStr] = None
    avatar_url: Optional[str] = None

class UserInDB(UserBase):
    id: int
    avatar_url: Optional[str] = None
    is_active: bool
    role: str = "user"
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class UserResponse(UserInDB):
    pass

class UserCreateByAdmin(BaseModel):
    """管理员创建用户"""
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=100)
    is_active: bool = True
    role: str = Field(default="user", pattern="^(superadmin|user)$")

class UserUpdateByAdmin(BaseModel):
    """管理员更新用户"""
    username: Optional[str] = Field(None, min_length=3, max_length=50)
    email: Optional[EmailStr] = None
    is_active: Optional[bool] = None
    role: Optional[str] = Field(None, pattern="^(superadmin|user)$")

class UserPasswordReset(BaseModel):
    """管理员重置用户密码"""
    password: str = Field(..., min_length=6, max_length=100)

class UserListResponse(BaseModel):
    items: List[UserResponse]
    total: int
    page: int
    page_size: int

# ==================== 认证相关 Schema ====================

class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int

class TokenPayload(BaseModel):
    sub: Optional[str] = None
    exp: Optional[int] = None

class LoginRequest(BaseModel):
    username: str
    password: str

class RefreshTokenRequest(BaseModel):
    refresh_token: str

# ==================== 视频相关 Schema ====================

class VideoBase(BaseModel):
    original_name: str

class VideoCreate(VideoBase):
    storage_key: str
    file_size: Optional[int] = None

class VideoUpdate(BaseModel):
    original_name: Optional[str] = None
    status: Optional[str] = None

class VideoInDB(VideoBase):
    id: int
    user_id: int
    storage_key: str
    file_size: Optional[int]
    duration: Optional[int]
    width: Optional[int]
    height: Optional[int]
    codec: Optional[str]
    status: str
    progress: int
    output_format: Optional[str]
    output_url: Optional[str]
    output_storage_key: Optional[str]
    thumbnail_url: Optional[str]
    thumbnail_storage_key: Optional[str]
    storage_folder: Optional[str]
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime]
    
    class Config:
        from_attributes = True

class VideoResponse(VideoInDB):
    pass

class VideoListResponse(BaseModel):
    items: List[VideoResponse]
    total: int
    page: int
    page_size: int

# ==================== 转码任务相关 Schema ====================

class ConversionTaskBase(BaseModel):
    output_format: str
    video_codec: Optional[str] = None
    audio_codec: Optional[str] = None
    resolution: Optional[str] = None
    bitrate: Optional[str] = None

class ConversionTaskCreate(ConversionTaskBase):
    video_id: int
    input_format: Optional[str] = None

class ConversionTaskUpdate(BaseModel):
    status: Optional[str] = None
    progress: Optional[int] = None
    error_log: Optional[str] = None

class ConversionTaskInDB(ConversionTaskBase):
    id: int
    video_id: int
    celery_task_id: Optional[str]
    input_format: Optional[str]
    status: str
    progress: int
    start_time: Optional[datetime]
    end_time: Optional[datetime]
    error_log: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True

class ConversionTaskResponse(ConversionTaskInDB):
    video: Optional[VideoResponse] = None

class ConversionRequest(BaseModel):
    video_id: int
    output_format: str = Field(..., pattern="^(mp4|webm|mov|avi|mkv)$")
    resolution: Optional[str] = Field(None, pattern="^(720p|1080p|1440p|2160p|480p|360p)$")
    video_codec: Optional[str] = "libx264"
    audio_codec: Optional[str] = "aac"
    bitrate: Optional[str] = None

# ==================== 文件夹相关 Schema ====================

class FolderBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)

class FolderCreate(FolderBase):
    parent_id: Optional[int] = None

class FolderUpdate(FolderBase):
    pass

class FolderInDB(FolderBase):
    id: int
    user_id: int
    parent_id: Optional[int]
    path: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True

class FolderResponse(FolderInDB):
    video_count: int = 0

class FolderTreeResponse(FolderInDB):
    children: List["FolderTreeResponse"] = []

# ==================== 上传相关 Schema ====================

class UploadInitRequest(BaseModel):
    filename: str
    file_size: int
    content_type: str
    chunk_size: Optional[int] = 5 * 1024 * 1024  # 5MB
    storage_folder: Optional[str] = None

class UploadInitResponse(BaseModel):
    upload_id: str
    chunks: int
    chunk_size: int

class UploadChunkRequest(BaseModel):
    upload_id: str
    chunk_index: int

class UploadCompleteRequest(BaseModel):
    upload_id: str
    filename: str
    chunks: int

class BatchUploadRequest(BaseModel):
    files: List[UploadInitRequest]

class BatchUploadResponse(BaseModel):
    upload_tasks: List[UploadInitResponse]

# ==================== 播放记录相关 Schema ====================

class PlayRecordCreate(BaseModel):
    video_id: int
    play_time: int = 0
    last_position: int = 0

class PlayRecordInDB(PlayRecordCreate):
    id: int
    user_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# ==================== 分页通用 Schema ====================

class PaginationParams(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)

class FilterParams(BaseModel):
    status: Optional[str] = None
    search: Optional[str] = None
    folder_id: Optional[int] = None
    sort_by: Optional[str] = "created_at"
    sort_order: Optional[str] = "desc"
