#!/usr/bin/env python3
"""
数据库初始化和修复脚本
"""
import os
import sys

# 获取backend目录
backend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'backend')
sys.path.insert(0, backend_dir)

# 设置环境变量
os.environ['DATABASE_URL'] = 'sqlite:///' + os.path.join(backend_dir, 'data', 'app.db')

print(f"Backend目录: {backend_dir}")
print(f"数据库URL: {os.environ['DATABASE_URL']}")

from app.db.session import engine, Base
from app.models.models import User, Video, ConversionTask, PlayRecord, Folder

def init_database():
    """初始化数据库，创建所有表"""
    print("正在初始化数据库...")
    
    # 确保数据目录存在
    data_dir = os.path.join(backend_dir, 'data')
    os.makedirs(data_dir, exist_ok=True)
    print(f"数据目录: {data_dir}")
    
    try:
        # 删除旧表（如果存在）
        print("删除旧表...")
        Base.metadata.drop_all(bind=engine)
        
        # 创建所有表
        print("创建新表...")
        Base.metadata.create_all(bind=engine)
        
        print("数据库初始化成功!")
        
        # 验证表是否创建成功
        from sqlalchemy import inspect
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        print(f"已创建的表: {tables}")
        
        return True
    except Exception as e:
        print(f"数据库初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_connection():
    """测试数据库连接"""
    print("测试数据库连接...")
    try:
        from app.db.session import SessionLocal
        db = SessionLocal()
        result = db.execute("SELECT 1")
        print("数据库连接正常")
        db.close()
        return True
    except Exception as e:
        print(f"数据库连接失败: {e}")
        return False

def test_create_user():
    """测试创建用户"""
    print("测试创建用户...")
    try:
        from app.db.session import SessionLocal
        from app.core.security import get_password_hash
        
        db = SessionLocal()
        
        # 创建测试用户
        test_user = User(
            username="testuser",
            email="test@test.com",
            password_hash=get_password_hash("testpass123")
        )
        
        db.add(test_user)
        db.commit()
        db.refresh(test_user)
        
        print(f"测试用户创建成功! ID: {test_user.id}")
        
        # 清理测试用户
        db.delete(test_user)
        db.commit()
        print("测试用户已删除")
        
        db.close()
        return True
    except Exception as e:
        print(f"创建用户失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("=" * 50)
    print("数据库初始化和测试工具")
    print("=" * 50)
    
    # 初始化数据库
    if init_database():
        # 测试连接
        if test_connection():
            # 测试创建用户
            test_create_user()
    
    print("=" * 50)
    print("完成")
    print("=" * 50)
