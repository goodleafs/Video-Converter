# 快速启动与问题排查

## 完整启动流程

### 终端 1 — 启动后端

```bash
cd backend
venv\Scripts\activate  # Windows
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 终端 2 — 启动前端

```bash
cd frontend
npm run dev
```

访问 http://localhost:3000

### 终端 3 — 启动 Celery Worker（可选，用于视频转码）

```bash
cd backend
venv\Scripts\activate
celery -A app.celery_worker.celery_app worker --loglevel=info
```

> 如果不启动 Celery Worker，后端会自动切换为线程池模式执行转码，不影响功能使用。

## 首次使用

1. 访问 http://localhost:3000/register 注册第一个账号
2. **第一个注册的用户自动成为超级管理员**，拥有全部权限
3. 之后注册的用户为一般用户，不能访问系统配置和用户管理

## 常见问题

### 问题 1：注册时显示"注册失败，请重试"

解决方案：
- 检查后端是否运行: 访问 `http://localhost:8000/health`
- 检查数据库是否创建: 查看 `backend/data/app.db` 是否存在
- 查看后端终端日志是否有错误信息

### 问题 2：CORS 错误

后端已配置 CORS 允许所有来源。如果还有问题：
- 检查 `frontend/.env` 中的 API 地址是否正确
- 检查后端日志中是否有 "Application startup complete"

### 问题 3：数据库错误

```bash
# 删除旧数据库重新创建（会丢失所有数据）
Remove-Item backend\data\app.db
# 重启后端服务，会自动创建表
```

### 问题 4：上传失败或超时

- 检查后端日志是否有详细错误信息
- 文件过大时系统会自动分片上传
- 确保 axios 拦截器正确处理了 FormData 的 Content-Type

### 问题 5：视频无法播放

- 视频需要先完成转码（状态为 completed）
- 检查 MinIO 服务是否正常运行
- 如果使用本地存储，检查 `uploads/` 目录权限

### 问题 6：非管理员用户能看到管理菜单

- 前端根据 `authStore.isAdmin` 控制菜单显隐
- 确保重启后端（新代码包含 role 字段判断）
- 退出重新登录以刷新 Token 中的用户信息

## 数据库维护

### 新增字段

系统使用 SQLAlchemy ORM，启动时自动创建表但不修改已有表。
如需给已有表加字段，手动执行 ALTER TABLE：

```bash
cd backend
python -c "
import sqlite3
conn = sqlite3.connect('data/app.db')
conn.execute(\"ALTER TABLE users ADD COLUMN role VARCHAR(20) DEFAULT 'user'\")
conn.close()
"
```

### 设置用户为超级管理员

```bash
cd backend
python -c "
import sqlite3
conn = sqlite3.connect('data/app.db')
conn.execute(\"UPDATE users SET role = 'superadmin' WHERE username = 'your_username'\")
conn.commit()
conn.close()
"
```

## 验证服务状态

| 服务 | 地址 |
|------|------|
| 前端 | http://localhost:3000 |
| 后端 API | http://localhost:8000 |
| API 文档 | http://localhost:8000/api/docs |
| 健康检查 | http://localhost:8000/health |
| MinIO Console | http://localhost:9001 |
| Flower（Celery监控） | http://localhost:5555 |
