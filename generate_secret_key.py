#!/usr/bin/env python3
"""
生成安全的 SECRET_KEY 用于 JWT Token 签名

使用方法:
    python generate_secret_key.py
    
输出示例:
    Generated SECRET_KEY: aBc123XyZ...（64字符随机字符串）
"""

import secrets
import string
import sys


def generate_secret_key(length: int = 64) -> str:
    """
    生成安全的随机密钥
    
    Args:
        length: 密钥长度，默认64字符
    
    Returns:
        随机生成的安全密钥
    """
    return secrets.token_urlsafe(length)


def generate_hex_key(length: int = 32) -> str:
    """
    生成十六进制格式的密钥
    
    Args:
        length: 字节数，默认32字节（64个十六进制字符）
    
    Returns:
        十六进制格式的密钥
    """
    return secrets.token_hex(length)


def main():
    print("=" * 60)
    print("SECRET_KEY 生成工具")
    print("=" * 60)
    print()
    
    urlsafe_key = generate_secret_key()
    print(f"方式1 - URL安全格式 (推荐):")
    print(f"SECRET_KEY={urlsafe_key}")
    print()
    
    hex_key = generate_hex_key()
    print(f"方式2 - 十六进制格式:")
    print(f"SECRET_KEY={hex_key}")
    print()
    
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
    custom_key = ''.join(secrets.choice(alphabet) for _ in range(64))
    print(f"方式3 - 自定义字符集:")
    print(f"SECRET_KEY={custom_key}")
    print()
    
    print("=" * 60)
    print("使用说明:")
    print("1. 复制上面任意一个 SECRET_KEY")
    print("2. 粘贴到 backend/.env 文件中")
    print("3. 确保不要将 SECRET_KEY 提交到版本控制系统")
    print("=" * 60)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())