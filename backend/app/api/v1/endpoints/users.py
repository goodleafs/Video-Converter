from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.api.deps import get_db, get_current_admin_user
from app.core.security import get_password_hash
from app.models.models import User
from app.schemas.schemas import (
    UserResponse,
    UserCreateByAdmin,
    UserUpdateByAdmin,
    UserPasswordReset,
    UserListResponse,
)
from app.core.logging import logger

router = APIRouter()


@router.get("", response_model=UserListResponse)
def list_users(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    search: Optional[str] = Query(None, description="搜索用户名或邮箱"),
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """获取用户列表（仅超级管理员）"""
    query = db.query(User)

    if search:
        query = query.filter(
            User.username.ilike(f"%{search}%") | User.email.ilike(f"%{search}%")
        )

    total = query.count()
    users = query.order_by(User.id.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    return UserListResponse(
        items=users,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{user_id}", response_model=UserResponse)
def get_user(
    user_id: int,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """获取用户详情（仅超级管理员）"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return user


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    user_in: UserCreateByAdmin,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """创建用户（仅超级管理员）"""
    # 检查用户名
    if db.query(User).filter(User.username == user_in.username).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already exists",
        )
    # 检查邮箱
    if db.query(User).filter(User.email == user_in.email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already exists",
        )

    user = User(
        username=user_in.username,
        email=user_in.email,
        password_hash=get_password_hash(user_in.password),
        is_active=user_in.is_active,
        role=user_in.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    logger.info(f"Admin created user: {user.username} (role: {user.role})")
    return user


@router.put("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    user_in: UserUpdateByAdmin,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """更新用户信息（仅超级管理员）"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # 检查用户名唯一性
    if user_in.username is not None and user_in.username != user.username:
        if db.query(User).filter(User.username == user_in.username).first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already exists",
            )
        user.username = user_in.username

    # 检查邮箱唯一性
    if user_in.email is not None and user_in.email != user.email:
        if db.query(User).filter(User.email == user_in.email).first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already exists",
            )
        user.email = user_in.email

    if user_in.is_active is not None:
        user.is_active = user_in.is_active

    if user_in.role is not None:
        user.role = user_in.role

    db.commit()
    db.refresh(user)

    logger.info(f"Admin updated user: {user.username} (role: {user.role})")
    return user


@router.delete("/{user_id}", status_code=status.HTTP_200_OK)
def delete_user(
    user_id: int,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """删除用户（仅超级管理员）"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete yourself",
        )

    # 不能删除其他超级管理员
    if user.role == "superadmin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete another superadmin",
        )

    db.delete(user)
    db.commit()

    logger.info(f"Admin deleted user: {user.username}")
    return {"message": "User deleted successfully"}


@router.post("/{user_id}/reset-password", status_code=status.HTTP_200_OK)
def reset_password(
    user_id: int,
    password_data: UserPasswordReset,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """重置用户密码（仅超级管理员）"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    user.password_hash = get_password_hash(password_data.password)
    db.commit()

    logger.info(f"Admin reset password for user: {user.username}")
    return {"message": "Password reset successfully"}
