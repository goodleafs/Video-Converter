import os
import subprocess
import json
import re
from typing import Dict, Optional, Tuple
from app.core.config import get_settings
from app.core.logging import logger
from app.utils.file_validator import validate_path_traversal

settings = get_settings()

class FFmpegService:
    ALLOWED_CODECS = {
        'video': ['libx264', 'libx265', 'libvpx-vp9', 'copy', 'none'],
        'audio': ['aac', 'mp3', 'libopus', 'copy', 'none']
    }
    ALLOWED_RESOLUTIONS = ['360p', '480p', '720p', '1080p', '1440p', '2160p']
    ALLOWED_FORMATS = ['mp4', 'webm', 'mov', 'avi', 'mkv']
    MAX_PATH_LENGTH = 4096
    
    def __init__(self):
        self.ffmpeg_path = settings.FFMPEG_PATH
        self.ffprobe_path = settings.FFPROBE_PATH
    
    def _validate_path(self, file_path: str, base_dir: str = None) -> bool:
        if not file_path or len(file_path) > self.MAX_PATH_LENGTH:
            return False
        
        dangerous_patterns = ['../', '..\\', '|', ';', '&', '$', '`', '\n', '\r']
        for pattern in dangerous_patterns:
            if pattern in file_path:
                logger.warning(f"Potentially dangerous path pattern detected: {pattern}")
                return False
        
        if base_dir:
            valid, _ = validate_path_traversal(file_path, base_dir)
            if not valid:
                return False
        
        abs_path = os.path.abspath(file_path)
        normalized = os.path.normpath(abs_path)
        
        if '..' in normalized:
            return False
        
        return True
    
    def _validate_codec(self, codec: str, codec_type: str) -> bool:
        if not codec or codec == 'none':
            return True
        
        allowed = self.ALLOWED_CODECS.get(codec_type, [])
        return codec in allowed
    
    def _validate_resolution(self, resolution: str) -> bool:
        if not resolution:
            return True
        return resolution in self.ALLOWED_RESOLUTIONS
    
    def _validate_format(self, fmt: str) -> bool:
        return fmt in self.ALLOWED_FORMATS
    
    def _validate_bitrate(self, bitrate: str) -> bool:
        if not bitrate:
            return True
        
        pattern = r'^\d+[kKmMgG]?$'
        return bool(re.match(pattern, bitrate))
    
    def get_video_info(self, file_path: str) -> Dict:
        if not self._validate_path(file_path):
            logger.error(f"Invalid file path: {file_path}")
            return {}
        
        if not os.path.exists(file_path):
            logger.error(f"File not found: {file_path}")
            return {}
        
        try:
            cmd = [
                self.ffprobe_path,
                '-v', 'error',
                '-show_entries', 'format=duration',
                '-show_entries', 'stream=width,height,codec_name',
                '-of', 'json',
                file_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, timeout=60)
            stdout_text = result.stdout.decode('utf-8', errors='ignore')
            data = json.loads(stdout_text)
            
            info = {}
            
            if 'format' in data and 'duration' in data['format']:
                info['duration'] = int(float(data['format']['duration']))
            
            if 'streams' in data:
                for stream in data['streams']:
                    if stream.get('codec_type') == 'video':
                        info['width'] = stream.get('width')
                        info['height'] = stream.get('height')
                        info['codec'] = stream.get('codec_name')
                        break
            
            return info
        except subprocess.TimeoutExpired:
            logger.error(f"FFprobe timeout for file: {file_path}")
            return {}
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse FFprobe output: {e}")
            return {}
        except Exception as e:
            logger.error(f"Failed to get video info: {e}")
            return {}
    
    def convert_video(
        self,
        input_path: str,
        output_path: str,
        output_format: str,
        video_codec: str = None,
        audio_codec: str = None,
        resolution: str = None,
        bitrate: str = None,
        progress_callback=None
    ) -> bool:
        if not self._validate_path(input_path):
            logger.error(f"Invalid input path: {input_path}")
            return False
        
        if not self._validate_path(output_path):
            logger.error(f"Invalid output path: {output_path}")
            return False
        
        if not self._validate_format(output_format):
            logger.error(f"Invalid output format: {output_format}")
            return False
        
        if video_codec and not self._validate_codec(video_codec, 'video'):
            logger.error(f"Invalid video codec: {video_codec}")
            return False
        
        if audio_codec and not self._validate_codec(audio_codec, 'audio'):
            logger.error(f"Invalid audio codec: {audio_codec}")
            return False
        
        if resolution and not self._validate_resolution(resolution):
            logger.error(f"Invalid resolution: {resolution}")
            return False
        
        if bitrate and not self._validate_bitrate(bitrate):
            logger.error(f"Invalid bitrate: {bitrate}")
            return False
        
        if not os.path.exists(input_path):
            logger.error(f"Input file not found: {input_path}")
            return False
        
        try:
            cmd = [self.ffmpeg_path, '-i', input_path]
            
            if video_codec and video_codec != 'none':
                cmd.extend(['-c:v', video_codec])
            else:
                if output_format == 'webm':
                    cmd.extend(['-c:v', 'libvpx-vp9'])
                else:
                    cmd.extend(['-c:v', 'libx264'])
            
            if audio_codec and audio_codec != 'none':
                cmd.extend(['-c:a', audio_codec])
            else:
                if output_format == 'webm':
                    cmd.extend(['-c:a', 'libopus'])
                else:
                    cmd.extend(['-c:a', 'aac'])
            
            if resolution:
                width, height = self._parse_resolution(resolution)
                cmd.extend(['-vf', f'scale={width}:{height}'])
            
            if bitrate:
                cmd.extend(['-b:v', bitrate])
            
            cmd.extend(['-preset', 'fast'])
            cmd.extend(['-pix_fmt', 'yuv420p'])
            cmd.append(output_path)
            
            cmd.extend(['-y'])
            
            logger.info(f"Starting conversion: input exists={os.path.exists(input_path)}")
            result = subprocess.run(cmd, capture_output=True, timeout=3600)
            
            if result.returncode == 0:
                logger.info(f"Conversion completed: {output_path}")
                return True
            else:
                stderr_text = result.stderr.decode('utf-8', errors='ignore')
                logger.error(f"Conversion failed: {stderr_text[:500]}")
                return False
        except subprocess.TimeoutExpired:
            logger.error(f"FFmpeg timeout for conversion")
            return False
        except Exception as e:
            logger.error(f"Conversion error: {e}")
            return False
    
    def generate_thumbnail(
        self,
        video_path: str,
        output_path: str,
        time: str = "00:00:01",
        width: int = 320
    ) -> bool:
        if not self._validate_path(video_path):
            logger.error(f"Invalid video path: {video_path}")
            return False
        
        if not self._validate_path(output_path):
            logger.error(f"Invalid output path: {output_path}")
            return False
        
        time_pattern = r'^\d{2}:\d{2}:\d{2}$'
        if not re.match(time_pattern, time):
            logger.error(f"Invalid time format: {time}")
            return False
        
        if not isinstance(width, int) or width < 1 or width > 4096:
            logger.error(f"Invalid width: {width}")
            return False
        
        try:
            cmd = [
                self.ffmpeg_path,
                '-i', video_path,
                '-ss', time,
                '-vframes', '1',
                '-vf', f'scale={width}:-1',
                '-q:v', '2',
                '-y',
                output_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, timeout=60)

            if result.returncode == 0:
                logger.info(f"Thumbnail generated: {output_path}")
                return True
            else:
                stderr_text = result.stderr.decode('utf-8', errors='ignore')
                logger.error(f"Thumbnail generation failed: {stderr_text[:500]}")
                return False
        except subprocess.TimeoutExpired:
            logger.error(f"Thumbnail generation timeout")
            return False
        except Exception as e:
            logger.error(f"Thumbnail generation error: {e}")
            return False
    
    def _parse_resolution(self, resolution: str) -> Tuple[int, int]:
        """解析分辨率字符串"""
        resolutions = {
            '360p': (640, 360),
            '480p': (854, 480),
            '720p': (1280, 720),
            '1080p': (1920, 1080),
            '1440p': (2560, 1440),
            '2160p': (3840, 2160),
        }
        return resolutions.get(resolution, (1920, 1080))
    
    def get_supported_formats(self) -> list:
        """获取支持的视频格式"""
        return ['mp4', 'webm', 'mov', 'avi', 'mkv']
    
    def get_supported_resolutions(self) -> list:
        """获取支持的分辨率"""
        return ['360p', '480p', '720p', '1080p', '1440p', '2160p']

# 全局实例
ffmpeg_service = FFmpegService()
