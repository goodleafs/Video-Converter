import os
import hashlib
import platform
from typing import Tuple, Optional
from fastapi import UploadFile
from app.core.logging import logger

VIDEO_MAGIC_NUMBERS = {
    b'\x00\x00\x00\x1c': 'mp4',
    b'\x00\x00\x00\x20': 'mp4',
    b'\x00\x00\x00\x18': 'mp4',
    b'\x1a\x45\xdf\xa3': 'webm',
    b'\x1a\x45\xdf\xa3': 'mkv',
    b'RIFF': 'avi',
    b'ftyp': 'mov',
    b'\x00\x00\x00\x14': 'mov',
    b'\x00\x00\x00\x08': 'mov',
}

ALLOWED_EXTENSIONS = {'.mp4', '.webm', '.mov', '.avi', '.mkv', '.flv', '.wmv'}
MAX_FILENAME_LENGTH = 255
IS_WINDOWS = platform.system() == 'Windows'


def validate_file_extension(filename: str) -> Tuple[bool, Optional[str]]:
    if not filename:
        return False, "Filename is empty"
    
    if len(filename) > MAX_FILENAME_LENGTH:
        return False, f"Filename too long (max {MAX_FILENAME_LENGTH} characters)"
    
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"File extension '{ext}' is not allowed. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
    
    return True, None


def validate_file_magic_number(file_content: bytes) -> Tuple[bool, Optional[str]]:
    if len(file_content) < 12:
        return False, "File too small to validate"
    
    header = file_content[:12]
    
    for magic, file_type in VIDEO_MAGIC_NUMBERS.items():
        if header.startswith(magic):
            return True, file_type
    
    if b'ftyp' in header[:12]:
        return True, 'mp4'
    
    return False, "Invalid file type. Only video files are allowed"


async def validate_upload_file(file: UploadFile) -> Tuple[bool, Optional[str]]:
    if not file.filename:
        return False, "No filename provided"
    
    valid, error = validate_file_extension(file.filename)
    if not valid:
        return False, error
    
    try:
        content = await file.read(1024)
        await file.seek(0)
        
        valid, file_type = validate_file_magic_number(content)
        if not valid:
            return False, file_type
        
        logger.info(f"File validated: {file.filename}, type: {file_type}")
        return True, file_type
        
    except Exception as e:
        logger.error(f"Error validating file: {e}")
        return False, f"Error validating file: {str(e)}"


def sanitize_filename(filename: str) -> str:
    if not filename:
        return ""
    
    filename = os.path.basename(filename)
    
    filename = ''.join(c for c in filename if c.isalnum() or c in '._- ')
    
    while '..' in filename:
        filename = filename.replace('..', '.')
    
    if len(filename) > MAX_FILENAME_LENGTH:
        name, ext = os.path.splitext(filename)
        filename = name[:MAX_FILENAME_LENGTH - len(ext)] + ext
    
    return filename


def validate_path_traversal(path: str, base_dir: str) -> Tuple[bool, Optional[str]]:
    """
    验证路径是否在允许的基础目录内，防止目录遍历攻击
    
    Args:
        path: 要验证的路径
        base_dir: 允许的基础目录
    
    Returns:
        (是否有效, 错误信息)
    """
    if not path:
        return False, "Path is empty"
    
    if not base_dir:
        return False, "Base directory is not specified"
    
    try:
        abs_path = os.path.normpath(os.path.abspath(path))
        abs_base = os.path.normpath(os.path.abspath(base_dir))
        
        if '..' in os.path.relpath(abs_path, abs_base):
            return False, "Path traversal detected"
        
        if not abs_path.startswith(abs_base + os.sep) and abs_path != abs_base:
            return False, "Path is outside base directory"
        
        return True, None
        
    except Exception as e:
        return False, f"Path validation error: {str(e)}"


def calculate_file_hash(file_path: str, algorithm: str = 'md5') -> Optional[str]:
    try:
        hash_obj = hashlib.new(algorithm)
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(8192), b''):
                hash_obj.update(chunk)
        return hash_obj.hexdigest()
    except Exception as e:
        logger.error(f"Error calculating file hash: {e}")
        return None