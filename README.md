# Video Converter

基于 FastAPI + Vue3 + FFmpeg + MinIO 的全栈视频转换系统。

支持视频上传、多格式/多分辨率转码、在线播放、用户管理和系统配置。

---

## 功能特性

| 功能 | 说明 |
|------|------|
| 📹 **视频上传** | 分片上传大文件、简单上传、文件夹选择 |
| 🔄 **视频转码** | FFmpeg 多格式（MP4/WebM/MOV/AVI/MKV），多分辨率（360p~2160p） |
| ▶️ **视频播放** | 基于 Video.js，支持 HTTP Range 请求、预签名 URL |
| 📂 **文件管理** | 文件夹 CRUD、树形结构、存储浏览 |
| 👥 **用户系统** | JWT 认证、注册/登录、Token 刷新 |
| 🔐 **角色权限** | 超级管理员 / 一般用户，RBAC 前端+后端双层控制 |
| ⚙️ **系统配置** | Web UI 管理 .env 配置，支持连接测试 |
| 📋 **异步任务** | Celery 异步队列，Redis 不可用时自动回退线程池 |

## 技术栈

### 后端
- **FastAPI** — Web 框架
- **SQLAlchemy + SQLite/MySQL** — 数据库 ORM
- **MinIO** — 对象存储
- **FFmpeg** — 视频转码
- **Celery + Redis** — 异步任务队列
- **Pydantic v2** — 数据验证
- **Docker** — 容器化部署

### 前端
- **Vue3** + Composition API
- **Element Plus** — UI 组件库
- **Pinia** — 状态管理
- **Vue Router** — 路由（含权限守卫）
- **Axios** — HTTP 请求（含 FormData 自动处理）
- **Video.js** — 视频播放器
- **Vite** — 构建工具

## 部署指南

### 部署方式对比

| 方式 | 适用场景 | 复杂度 | 推荐 |
|------|---------|--------|------|
| ☀️ **Docker Compose** | 生产环境 / 快速体验 | 低 | **首选** |
| 🛠️ **本地开发模式** | 开发调试 / 二次开发 | 中 | 开发环境 |
| 🚀 **生产部署** | 正式上线 / 公网服务 | 中 | 生产环境 |

---

### 方式一：Docker Compose 部署（推荐）

一键启动全部服务，适合生产环境和快速体验。

#### 前置条件

- Docker 24+
- Docker Compose v2+

#### 启动

```bash
# 克隆项目
git clone <repository-url>
cd video-converter

# 创建数据目录
mkdir -p backend/data backend/uploads backend/temp

# 启动所有服务
docker compose up -d

# 查看日志
docker compose logs -f
```

#### 服务列表

| 服务 | 访问地址 | 说明 |
|------|---------|------|
| 前端 | http://localhost:3000 | Vue3 SPA |
| 后端 API | http://localhost:8000 | FastAPI |
| API 文档 | http://localhost:8000/api/docs | Swagger UI |
| MinIO 控制台 | http://localhost:9001 | 账号: `minioadmin` / `minioadmin` |
| Flower 监控 | http://localhost:5555 | Celery 任务监控 |

#### 停止

```bash
docker compose down          # 停止服务，保留数据
docker compose down -v       # 停止服务并删除数据卷
```

#### 自定义配置

编辑 `docker-compose.yml` 中的环境变量，或创建 `.env` 文件：

```bash
# 在项目根目录创建 .env 文件
echo "SECRET_KEY=your-strong-secret-key" >> .env
```

常用自定义变量：

```env
# 数据库（默认 SQLite，可切换 MySQL）
DATABASE_URL=mysql://user:pass@mysql-host:3306/videoconverter

# MinIO 认证信息
MINIO_ACCESS_KEY=my-access-key
MINIO_SECRET_KEY=my-secret-key

# 应用密钥（生产环境必须修改）
SECRET_KEY=generate-a-strong-random-key
```

---

### 方式二：本地开发模式

适合代码开发和调试。

#### 前置条件

- Python 3.10+
- Node.js 18+
- FFmpeg（[下载](https://ffmpeg.org/download.html)）已加入系统 PATH
- Docker（可选，用于启动 Redis 和 MinIO）

#### 1. 安装 FFmpeg

**Windows:** 下载 [FFmpeg](https://ffmpeg.org/download.html)，解压后将 `bin` 目录添加到系统 PATH。

**macOS:**
```bash
brew install ffmpeg
```

**Ubuntu/Debian:**
```bash
sudo apt-get update && sudo apt-get install ffmpeg
```

#### 2. 配置后端

```bash
cd backend

# 创建虚拟环境
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 创建环境变量文件
cp .env.example .env
```

编辑 `.env` 文件，至少修改以下配置：
```env
# 必须修改：设置一个强密钥用于 JWT 签名
SECRET_KEY=your-strong-secret-key-change-in-production

# 数据库路径（默认 SQLite）
DATABASE_URL=sqlite:///./data/app.db

# MinIO（如果不需要 MinIO，下方注释即可）
MINIO_ENDPOINT=192.168.1.242:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
MINIO_BUCKET_NAME=videos
MINIO_USE_SSL=False
```

#### 3. 启动依赖服务（可选）

```bash
# 启动 Redis（用于异步转码和上传会话缓存）
docker run -d -p 6379:6379 redis:7-alpine

# 启动 MinIO（用于对象存储）
docker run -d -p 9000:9000 -p 9001:9001 \
  -e MINIO_ROOT_USER=minioadmin \
  -e MINIO_ROOT_PASSWORD=minioadmin \
  minio/minio server /data --console-address ":9001"
```

> 不启动 Redis 和 MinIO 也不影响核心功能：转码会自动降级为线程池，文件会保存到本地磁盘。

#### 4. 启动后端

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

常用选项：
- `--reload` — 代码修改自动重启（仅开发环境使用）
- `--host 0.0.0.0` — 监听所有网卡，局域网可访问
- `--port 8000` — 端口号

#### 5. 启动前端

```bash
cd frontend
npm install

# 创建前端环境变量
echo "VITE_API_BASE_URL=http://localhost:8000/api/v1" > .env

# 启动开发服务器
npm run dev
```

访问 http://localhost:3000

#### 6. 启动 Celery Worker（可选）

```bash
cd backend
venv\Scripts\activate
celery -A app.celery_worker.celery_app worker --loglevel=info
```

> 不启动 Worker 也不影响使用：当 Redis 不可用时，转码任务会自动在当前进程中执行。

---

### 方式三：生产部署

基于 Docker Compose 的生产优化方案。

#### 1. 准备生产环境 .env 文件

```bash
cd video-converter

# 创建 .env 文件（docker compose 会自动读取）
cat > .env << 'EOF'
# 安全密钥（务必修改为随机字符串）
SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(32))")

# 数据库（建议生产环境使用 MySQL/PostgreSQL）
# DATABASE_URL=mysql://user:password@mysql-host:3306/videoconverter

# MinIO 配置
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
EOF
```

#### 2. 数据持久化

Docker Compose 已配置数据卷，数据会持久化在 Docker 卷中：

| 数据 | 存储位置 | 说明 |
|------|---------|------|
| 数据库文件 | `backend/data/app.db` | SQLite 数据库 |
| 本地上传 | `backend/uploads/` | MinIO 不可用时的文件存储 |
| 临时文件 | `backend/temp/` | 转码中间文件 |
| MinIO 数据 | Docker 卷 `minio_data` | 对象存储数据 |
| Redis 数据 | Docker 卷 `redis_data` | 缓存数据 |

建议定期备份 `backend/data/app.db` 和 MinIO 数据。

#### 3. 使用反向代理（Nginx）

如需暴露到公网，建议在前面加一层 Nginx：

```nginx
# /etc/nginx/sites-available/video-converter
server {
    listen 80;
    server_name your-domain.com;

    # 前端静态文件
    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    # 后端 API
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }

    # 视频流媒体（需要更大的超时时间）
    location /api/v1/videos/stream {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 600s;
        proxy_buffering off;
    }

    # WebSocket（如需实时进度）
    location /ws {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

#### 4. Docker Compose 生产优化

```bash
# 生产模式启动（取消 --reload 以提升性能）
docker compose up -d

# 查看服务状态
docker compose ps

# 查看实时日志
docker compose logs -f --tail=100
```

#### 5. 设置 HTTPS（Let's Encrypt）

```bash
# 安装 certbot
sudo apt-get install certbot python3-certbot-nginx

# 申请证书
sudo certbot --nginx -d your-domain.com
```

---

### 环境变量参考

#### 后端 `.env` 配置

| 变量 | 必填 | 默认值 | 说明 |
|------|------|--------|------|
| `DEBUG` | 否 | `True` | 调试模式，生产环境设为 `False` |
| `SECRET_KEY` | **是** | — | JWT 签名密钥，生产环境用随机字符串 |
| `DATABASE_URL` | 否 | `sqlite:///./data/app.db` | 支持 SQLite / MySQL / PostgreSQL |
| `REDIS_URL` | 否 | — | Redis 连接地址，用于上传会话缓存 |
| `MINIO_ENDPOINT` | 否 | — | MinIO 服务器地址 |
| `MINIO_ACCESS_KEY` | 否 | — | MinIO 访问密钥 |
| `MINIO_SECRET_KEY` | 否 | — | MinIO 秘密密钥 |
| `MINIO_BUCKET_NAME` | 否 | `videos` | MinIO 存储桶名称 |
| `MINIO_USE_SSL` | 否 | `False` | 是否使用 HTTPS 连接 MinIO |
| `CELERY_BROKER_URL` | 否 | — | Celery 消息队列地址 |
| `CELERY_RESULT_BACKEND` | 否 | — | Celery 结果存储地址 |
| `CORS_ORIGINS` | 否 | `*` | 允许跨域的域名 |
| `UPLOAD_CHUNK_SIZE` | 否 | `5242880` | 分片大小（字节），默认 5MB |
| `MAX_UPLOAD_SIZE` | 否 | `10737418240` | 最大上传大小（字节），默认 10GB |
| `FFMPEG_PATH` | 否 | `ffmpeg` | FFmpeg 可执行文件路径 |
| `FFPROBE_PATH` | 否 | `ffprobe` | FFprobe 可执行文件路径 |

#### 数据库 URL 格式参考

```ini
# SQLite（开发环境）
DATABASE_URL=sqlite:///./data/app.db

# MySQL
DATABASE_URL=mysql://username:password@host:3306/dbname

# PostgreSQL
DATABASE_URL=postgresql://username:password@host:5432/dbname
```

#### 前端环境变量

| 变量 | 必填 | 默认值 | 说明 |
|------|------|--------|------|
| `VITE_API_BASE_URL` | **是** | — | 后端 API 地址，如 `http://localhost:8000/api/v1` |

---

### 验证部署

启动后访问以下地址确认服务正常：

| 检查项 | 地址 | 预期结果 |
|--------|------|---------|
| 前端 | http://localhost:3000 | 显示登录页面 |
| API 健康检查 | http://localhost:8000/health | `{"status": "healthy"}` |
| API 文档 | http://localhost:8000/api/docs | Swagger 界面 |
| MinIO 控制台 | http://localhost:9001 | 登录页面 |

### 首次使用

1. 打开 http://localhost:3000/register 注册第一个账号
2. **第一个注册的用户自动成为超级管理员**
3. 之后注册的用户为**一般用户**，不能访问系统配置和用户管理
4. 上传视频 → 创建转码任务 → 等待完成 → 在线播放

## API 概览

所有接口以 `/api/v1` 为前缀，完整文档见 http://localhost:8000/api/docs

### 认证 `/auth`
| 方法 | 路径 | 权限 |
|------|------|------|
| POST | `/auth/register` | 公开 |
| POST | `/auth/login` | 公开 |
| POST | `/auth/refresh` | 公开（需 refresh_token） |
| GET | `/auth/me` | 登录用户 |
| POST | `/auth/logout` | 登录用户 |

### 用户管理 `/users`
仅超级管理员可访问。
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/users` | 用户列表（分页/搜索） |
| GET | `/users/{id}` | 用户详情 |
| POST | `/users` | 创建用户 |
| PUT | `/users/{id}` | 编辑用户 |
| DELETE | `/users/{id}` | 删除用户 |
| POST | `/users/{id}/reset-password` | 重置密码 |

### 视频 `/videos`
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/videos` | 视频列表 |
| GET | `/videos/{id}` | 视频详情 |
| PUT | `/videos/{id}` | 更新信息 |
| DELETE | `/videos/{id}` | 删除视频 |
| GET | `/videos/{id}/play` | 播放链接 |
| GET | `/videos/{id}/download` | 下载链接 |

### 上传 `/upload`
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/upload/init` | 初始化分片上传 |
| POST | `/upload/chunk` | 上传分片 |
| POST | `/upload/complete` | 完成上传 |
| POST | `/upload/simple` | 简单上传 |

### 转码任务 `/tasks`
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/tasks/convert` | 创建转码任务 |
| GET | `/tasks` | 任务列表 |
| GET | `/tasks/{id}` | 任务详情 |
| POST | `/tasks/{id}/cancel` | 取消任务 |
| DELETE | `/tasks/{id}` | 删除任务 |

### 文件夹 `/storage`
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/storage/folders` | 文件夹树 |
| POST | `/storage/folders` | 创建文件夹 |
| PUT | `/storage/folders/{id}` | 重命名 |
| DELETE | `/storage/folders/{id}` | 删除 |
| GET | `/storage/folders/{id}/videos` | 文件夹内视频 |

### 系统配置 `/config`
仅超级管理员可访问。
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/config` | 获取全部配置 |
| PUT | `/config?section={section}` | 更新配置区块 |
| POST | `/config/test` | 测试服务连接 |

## 用户角色

| 角色 | 可访问功能 |
|------|-----------|
| `superadmin` | 全部功能（含系统配置、用户管理） |
| `user` | 视频上传/管理、转码任务、播放、文件夹管理 |

> 第一个注册的用户自动获得 `superadmin` 角色。

## 项目结构

```
video-converter/
├── backend/                     # FastAPI 后端
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py          # 依赖注入（get_db, get_current_user, get_current_admin_user）
│   │   │   └── v1/
│   │   │       ├── api.py       # 路由汇总
│   │   │       └── endpoints/
│   │   │           ├── auth.py      # 认证接口
│   │   │           ├── videos.py    # 视频接口
│   │   │           ├── upload.py    # 上传接口
│   │   │           ├── tasks.py     # 转码任务接口
│   │   │           ├── storage.py   # 存储管理接口
│   │   │           ├── config.py    # 系统配置接口
│   │   │           └── users.py     # 用户管理接口
│   │   ├── celery_worker/           # Celery 任务
│   │   ├── core/                    # 核心配置 / 安全 / 日志
│   │   ├── db/                      # 数据库会话
│   │   ├── models/                  # SQLAlchemy 模型
│   │   ├── schemas/                 # Pydantic 数据模型
│   │   ├── services/                # 业务服务层
│   │   └── main.py                  # 应用入口
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/                    # Vue3 前端
│   ├── src/
│   │   ├── api/                 # API 客户端（8 个模块）
│   │   ├── components/
│   │   │   └── common/
│   │   │       └── MainLayout.vue  # 主布局
│   │   ├── router/              # 路由（含权限守卫）
│   │   ├── stores/              # Pinia 状态管理
│   │   ├── utils/               # 工具函数（Axios 封装）
│   │   ├── views/               # 10 个页面
│   │   ├── App.vue
│   │   └── main.js
│   ├── package.json
│   └── vite.config.js
│
├── docker-compose.yml           # Docker Compose（一键部署）
├── DIAGNOSIS.md                 # 诊断记录（历史）
├── TROUBLESHOOTING.md           # 启动指南与问题排查
└── README.md                    # 本文件
```

## 支持的转码格式

### 视频格式
MP4 (H.264/AAC)、WebM (VP9/Opus)、MOV (H.264/AAC)、AVI、MKV

### 分辨率
360p、480p、720p、1080p、1440p、2160p

## 数据库迁移

系统使用 SQLAlchemy ORM，启动时自动建表但不修改已有表。
如需给已有表加字段，手动执行 ALTER TABLE：

```bash
cd backend
python -c "
import sqlite3
conn = sqlite3.connect('data/app.db')
conn.execute(\"ALTER TABLE users ADD COLUMN role VARCHAR(20) DEFAULT 'user'\")
conn.commit()
conn.close()
"
```

## 开发计划

- [ ] WebSocket 实时进度推送
- [ ] 批量转码
- [ ] 视频预览功能
- [ ] API 限流和频率控制
- [ ] OAuth 第三方登录

## 许可证

MIT License
