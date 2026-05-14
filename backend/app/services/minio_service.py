import os
from datetime import timedelta
from typing import Optional
from minio import Minio
from minio.error import S3Error
from app.core.config import get_settings
from app.core.logging import logger

settings = get_settings()

class MinIOService:
    def __init__(self):
        self.client: Optional[Minio] = None
        self.bucket_name = settings.MINIO_BUCKET_NAME
        
        if not all([settings.MINIO_ENDPOINT, settings.MINIO_ACCESS_KEY, settings.MINIO_SECRET_KEY]):
            logger.warning(
                "MinIO configuration incomplete. File storage will use local filesystem. "
                "Set MINIO_ENDPOINT, MINIO_ACCESS_KEY, and MINIO_SECRET_KEY in .env"
            )
            return
        
        try:
            self.client = Minio(
                settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=settings.MINIO_USE_SSL,
                region=settings.MINIO_REGION
            )
            self._ensure_bucket()
        except Exception as e:
            logger.warning(f"Failed to initialize MinIO client: {e}. Using local storage.")
            self.client = None
    
    def _ensure_bucket(self):
        if not self.client:
            return
        try:
            if not self.client.bucket_exists(self.bucket_name):
                self.client.make_bucket(self.bucket_name)
                logger.info(f"Created bucket: {self.bucket_name}")
        except S3Error as e:
            logger.error(f"Failed to create bucket: {e}")
            raise
    
    def upload_file(self, object_name: str, file_path: str, content_type: str = None):
        if not self.client:
            logger.warning("MinIO not configured, skipping upload")
            return
        
        try:
            if content_type is None:
                content_type = self._get_content_type(file_path)
            
            self.client.fput_object(
                self.bucket_name,
                object_name,
                file_path,
                content_type=content_type
            )
            logger.info(f"Uploaded file: {object_name}")
        except S3Error as e:
            logger.error(f"Failed to upload file: {e}")
            raise
    
    def upload_bytes(self, object_name: str, data: bytes, content_type: str = "application/octet-stream"):
        if not self.client:
            logger.warning("MinIO not configured, skipping upload")
            return
        
        from io import BytesIO
        try:
            data_stream = BytesIO(data)
            self.client.put_object(
                self.bucket_name,
                object_name,
                data_stream,
                len(data),
                content_type=content_type
            )
            logger.info(f"Uploaded bytes: {object_name}")
        except S3Error as e:
            logger.error(f"Failed to upload bytes: {e}")
            raise
    
    def download_file(self, object_name: str, file_path: str):
        if not self.client:
            raise RuntimeError("MinIO not configured")
        
        try:
            self.client.fget_object(self.bucket_name, object_name, file_path)
            logger.info(f"Downloaded file: {object_name}")
        except S3Error as e:
            logger.error(f"Failed to download file: {e}")
            raise
    
    def delete_object(self, object_name: str):
        if not self.client:
            logger.warning("MinIO not configured, skipping delete")
            return
        
        try:
            self.client.remove_object(self.bucket_name, object_name)
            logger.info(f"Deleted object: {object_name}")
        except S3Error as e:
            logger.error(f"Failed to delete object: {e}")
            raise
    
    def get_presigned_url(self, object_name: str, expiry: int = 3600, for_download: bool = False) -> str:
        if not self.client:
            raise RuntimeError("MinIO not configured")
        
        try:
            if for_download:
                url = self.client.presigned_get_object(
                    self.bucket_name,
                    object_name,
                    expires=timedelta(seconds=expiry),
                    response_headers={"response-content-disposition": f"attachment; filename=\"{object_name}\""}
                )
            else:
                url = self.client.presigned_get_object(
                    self.bucket_name,
                    object_name,
                    expires=timedelta(seconds=expiry)
                )
            return url
        except S3Error as e:
            logger.error(f"Failed to generate presigned URL: {e}")
            raise
    
    def get_presigned_upload_url(self, object_name: str, expiry: int = 3600) -> str:
        if not self.client:
            raise RuntimeError("MinIO not configured")
        
        try:
            url = self.client.presigned_put_object(
                self.bucket_name,
                object_name,
                expires=timedelta(seconds=expiry)
            )
            return url
        except S3Error as e:
            logger.error(f"Failed to generate presigned upload URL: {e}")
            raise
    
    def object_exists(self, object_name: str) -> bool:
        if not self.client:
            return False
        
        try:
            self.client.stat_object(self.bucket_name, object_name)
            return True
        except S3Error:
            return False
    
    def list_folders(self, prefix: str = "") -> list:
        """列出 MinIO 中的文件夹（公共前缀）。
        
        MinIO/S3 中"文件夹"实质是对象键的前缀，
        通过 delimiter='/' 列出公共前缀模拟文件夹。
        """
        if not self.client:
            logger.warning("MinIO not configured, cannot list folders")
            return []
        
        try:
            # list_objects 使用 delimiter='/' 时，
            # 公共前缀以 Object(is_dir=True) 的形式返回
            objects = self.client.list_objects(
                self.bucket_name,
                prefix=prefix,
                recursive=False,
            )
            folders = []
            for obj in objects:
                if obj.is_dir:
                    # obj.object_name 形如 "user_id/folder_name/"
                    relative = obj.object_name[len(prefix):].rstrip('/')
                    if relative:
                        folders.append(relative)
            return sorted(folders)
        except Exception as e:
            logger.error(f"Failed to list folders: {e}")
            return []
    
    def create_folder(self, folder_path: str) -> bool:
        """在 MinIO 中创建文件夹（实质是创建空对象加 / 后缀）。"""
        if not self.client:
            logger.warning("MinIO not configured, cannot create folder")
            return False
        
        folder_key = folder_path if folder_path.endswith('/') else folder_path + '/'
        try:
            from io import BytesIO
            self.client.put_object(
                self.bucket_name,
                folder_key,
                BytesIO(b""),
                0,
                content_type="application/x-directory",
            )
            logger.info(f"Created folder: {folder_key}")
            return True
        except Exception as e:
            logger.error(f"Failed to create folder {folder_key}: {e}")
            return False
    
    def _get_content_type(self, file_path: str) -> str:
        """根据文件扩展名获取Content-Type"""
        ext = os.path.splitext(file_path)[1].lower()
        content_types = {
            '.mp4': 'video/mp4',
            '.webm': 'video/webm',
            '.mov': 'video/quicktime',
            '.avi': 'video/x-msvideo',
            '.mkv': 'video/x-matroska',
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.gif': 'image/gif',
        }
        return content_types.get(ext, 'application/octet-stream')

# 全局实例
minio_service = MinIOService()
