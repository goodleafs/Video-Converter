from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.api.v1.api import api_router
from app.core.config import get_settings
from app.core.logging import setup_logging, logger
from app.db.session import engine, Base

settings = get_settings()

# 设置日志
setup_logging()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时创建数据库表
    logger.info("Creating database tables...")
    Base.metadata.create_all(bind=engine)
    
    # 迁移：给已有数据库添加新字段（SQLite 不支持 ALTER 以外的 DDL）
    import sqlalchemy as sa
    try:
        inspector = sa.inspect(engine)
        existing_cols = {c['name'] for c in inspector.get_columns('videos')}
        
        if 'storage_folder' not in existing_cols:
            with engine.connect() as conn:
                conn.execute(sa.text("ALTER TABLE videos ADD COLUMN storage_folder VARCHAR(255)"))
                conn.commit()
            logger.info("Database migration: added storage_folder column to videos table")
    except Exception as e:
        logger.warning(f"Database migration skipped (table may not exist yet): {e}")
    
    logger.info("Database tables created")
    
    yield
    
    # 关闭时的清理工作
    logger.info("Shutting down...")

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Video Converter API - FastAPI + SQLite + MinIO + FFmpeg",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan
)

# CORS配置
cors_origins = settings.cors_origins_list
if cors_origins == ["*"] and not settings.DEBUG:
    logger.warning("CORS allows all origins. This is not recommended for production!")

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["Authorization", "Content-Type", "Accept", "Origin", "X-Requested-With"],
    max_age=3600,
)

# 注册路由
app.include_router(api_router, prefix="/api/v1")

@app.get("/")
def root():
    return {
        "message": "Welcome to Video Converter API",
        "docs": "/api/docs",
        "version": settings.APP_VERSION
    }

@app.get("/health")
def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
