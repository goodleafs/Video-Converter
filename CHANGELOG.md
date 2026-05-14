# Changelog

## [1.0.0] — 2026-05-14

### 项目初始化
- 初始化 Git 仓库，创建完整项目骨架
- 配置 Docker Compose 一键部署（FastAPI + Celery Worker + MinIO + Redis + Flower）
- 添加项目文档（README、DIAGNOSIS、TROUBLESHOOTING、CHANGELOG）

### 新增功能

#### 用户系统
- JWT 认证（注册/登录/Token 刷新/登出）
- 角色权限控制（`superadmin` / `user`），前后端双层拦截
- 第一个注册用户自动成为超级管理员
- 用户管理 CRUD（列表/创建/编辑/删除/重置密码），仅超级管理员可操作

#### 视频管理
- 视频列表（分页、搜索、状态筛选）
- 视频上传：分片上传（支持大文件断点续传）+ 简单上传
- 上传时可选择存储文件夹
- 视频播放：支持 HTTP Range 请求（206 Partial Content）、Video.js 播放器
- 视频下载：预签名 URL

#### 转码服务
- 基于 FFmpeg 的多格式转换（MP4 / WebM / MOV / AVI / MKV）
- 多分辨率支持（360p / 480p / 720p / 1080p / 1440p / 2160p）
- 可配置视频/音频编码器和码率
- Celery 异步任务队列，Redis 不可用时自动降级为线程池
- 任务列表及实时进度追踪

#### 存储管理
- MinIO 对象存储集成，自动回退本地磁盘
- 用户文件夹按用户名命名
- 文件夹 CRUD（创建/重命名/删除/树形结构）
- 文件夹内视频列表

#### 系统配置
- Web 界面管理 `.env` 配置项
- 7 个配置标签页：应用 / 数据库 / Redis / MinIO / Celery / 上传 / FFmpeg
- 每个标签页含功能说明
- Redis/Celery 支持密码字段（URL 自动解析/嵌入）
- 一键测试服务连接（数据库 / Redis / MinIO / FFmpeg）

#### 概览仪表盘
- 统计卡片（视频总数、完成任务、待处理任务、处理中）
- 最近上传视频列表
- 系统功能说明（6 大功能模块介绍）

### 后端架构
- **框架**：FastAPI + SQLAlchemy ORM
- **数据库**：SQLite（开发）/ MySQL（生产）/ PostgreSQL（生产）
- **认证**：bcrypt 密码哈希 + JWT（access/refresh token）
- **依赖注入**：get_db / get_current_user / get_current_admin_user
- **API 端点**：7 组 RESTful 接口（auth / users / videos / upload / tasks / storage / config）
- **错误处理**：统一日志记录 + HTTPException

### 前端架构
- **框架**：Vue 3 Composition API + Element Plus 2.13
- **状态管理**：Pinia（auth / video / task）
- **路由**：Vue Router，含登录守卫和管理员守卫
- **HTTP**：Axios 封装，自动处理 FormData Content-Type
- **视频播放**：Video.js
- **构建**：Vite

### 修复
- 修复上传超时（全局 Content-Type 覆盖 FormData boundary）
- 修复分片上传 422 错误
- 修复视频播放失败（添加 HTTP Range 支持）

### 文档
- 完善部署指南（Docker Compose / 本地开发 / 生产部署）
- 添加 API 概览表
- 添加环境变量参考
- 添加数据库迁移说明
- 添加常见问题排查
