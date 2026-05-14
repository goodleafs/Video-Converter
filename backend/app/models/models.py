from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text, BigInteger, Table
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.session import Base

# 视频文件夹关联表
video_folders = Table(
    'video_folders',
    Base.metadata,
    Column('video_id', Integer, ForeignKey('videos.id'), primary_key=True),
    Column('folder_id', Integer, ForeignKey('folders.id'), primary_key=True)
)

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    avatar_url = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True)
    role = Column(String(20), default='user')  # 'superadmin' or 'user'
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # 关系
    videos = relationship("Video", back_populates="user", cascade="all, delete-orphan")
    folders = relationship("Folder", back_populates="user", cascade="all, delete-orphan")
    play_records = relationship("PlayRecord", back_populates="user", cascade="all, delete-orphan")

class Video(Base):
    __tablename__ = "videos"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    original_name = Column(String(255), nullable=False)
    storage_key = Column(String(255), nullable=False, unique=True, index=True)
    file_size = Column(BigInteger, nullable=True)
    duration = Column(Integer, nullable=True)  # 秒
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    codec = Column(String(50), nullable=True)
    status = Column(String(20), default="pending")  # pending, processing, completed, failed
    progress = Column(Integer, default=0)  # 0-100
    output_format = Column(String(20), nullable=True)
    output_url = Column(String(500), nullable=True)
    output_storage_key = Column(String(500), nullable=True)  # Rustfs 对象键
    thumbnail_url = Column(String(500), nullable=True)
    thumbnail_storage_key = Column(String(500), nullable=True)  # Rustfs 缩略图对象键
    storage_folder = Column(String(255), nullable=True)  # 用户选择的 MinIO 存储文件夹
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)
    
    # 关系
    user = relationship("User", back_populates="videos")
    tasks = relationship("ConversionTask", back_populates="video", cascade="all, delete-orphan")
    play_records = relationship("PlayRecord", back_populates="video", cascade="all, delete-orphan")
    folders = relationship("Folder", secondary=video_folders, back_populates="videos")

class ConversionTask(Base):
    __tablename__ = "conversion_tasks"
    
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"), nullable=False)
    celery_task_id = Column(String(255), nullable=True)
    input_format = Column(String(20), nullable=True)
    output_format = Column(String(20), nullable=False)
    video_codec = Column(String(50), nullable=True)
    audio_codec = Column(String(50), nullable=True)
    resolution = Column(String(20), nullable=True)
    bitrate = Column(String(20), nullable=True)
    status = Column(String(20), default="pending")  # pending, processing, completed, failed, cancelled
    progress = Column(Integer, default=0)
    start_time = Column(DateTime(timezone=True), nullable=True)
    end_time = Column(DateTime(timezone=True), nullable=True)
    error_log = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # 关系
    video = relationship("Video", back_populates="tasks")

class PlayRecord(Base):
    __tablename__ = "play_records"
    
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    play_time = Column(Integer, default=0)  # 播放时长（秒）
    last_position = Column(Integer, default=0)  # 上次播放位置
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # 关系
    video = relationship("Video", back_populates="play_records")
    user = relationship("User", back_populates="play_records")

class Folder(Base):
    __tablename__ = "folders"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String(255), nullable=False)
    parent_id = Column(Integer, ForeignKey("folders.id"), nullable=True)
    path = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # 关系
    user = relationship("User", back_populates="folders")
    parent = relationship("Folder", remote_side=[id], backref="children")
    videos = relationship("Video", secondary=video_folders, back_populates="folders")
