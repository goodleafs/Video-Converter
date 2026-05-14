# Video Converter — Frontend

Vue3 + Element Plus 前端应用，提供视频管理、转码任务、系统配置等界面。

> 完整文档请查看项目根目录 [README.md](../README.md)。

## 快速命令

```bash
# 安装依赖
npm install

# 开发环境
npm run dev          # 访问 http://localhost:3000

# 构建
npm run build

# 代码格式化
npm run format
```

## 项目结构

```
src/
├── api/              # API 客户端（auth, video, upload, task, storage, config, user）
├── components/       # 组件（MainLayout 主布局）
├── router/           # 路由（含权限守卫）
├── stores/           # 状态管理（auth, video, task）
├── utils/            # 工具函数（Axios 封装，含 FormData 处理）
├── views/            # 页面（Dashboard, Videos, Upload, Tasks, Player, Users, Settings, Login, Register）
├── App.vue
└── main.js
```

## 路由权限

| 路径 | 页面 | 权限 |
|------|------|------|
| `/login`, `/register` | 登录/注册 | 公开 |
| `/dashboard`, `/videos`, `/upload`, `/tasks`, `/player/:id` | 主要功能 | 登录用户 |
| `/users`, `/settings` | 用户管理/系统配置 | 超级管理员 |

## 环境变量

```env
VITE_API_BASE_URL=http://localhost:8000/api/v1
```
