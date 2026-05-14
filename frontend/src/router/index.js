import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import MainLayout from '@/components/common/MainLayout.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/login',
      name: 'Login',
      component: () => import('@/views/Login.vue'),
      meta: { public: true }
    },
    {
      path: '/register',
      name: 'Register',
      component: () => import('@/views/Register.vue'),
      meta: { public: true }
    },
    {
      path: '/',
      component: MainLayout,
      redirect: '/dashboard',
      children: [
        {
          path: 'dashboard',
          name: 'Dashboard',
          component: () => import('@/views/Dashboard.vue'),
          meta: { title: '概览' }
        },
        {
          path: 'videos',
          name: 'Videos',
          component: () => import('@/views/Videos.vue'),
          meta: { title: '视频管理' }
        },
        {
          path: 'upload',
          name: 'Upload',
          component: () => import('@/views/Upload.vue'),
          meta: { title: '上传视频' }
        },
        {
          path: 'tasks',
          name: 'Tasks',
          component: () => import('@/views/Tasks.vue'),
          meta: { title: '转码任务' }
        },
        {
          path: 'users',
          name: 'Users',
          component: () => import('@/views/Users.vue'),
          meta: { title: '用户管理', admin: true }
        },
        {
          path: 'settings',
          name: 'Settings',
          component: () => import('@/views/Settings.vue'),
          meta: { title: '系统配置', admin: true }
        },
        {
          path: 'player/:id',
          name: 'Player',
          component: () => import('@/views/Player.vue'),
          meta: { title: '视频播放' }
        }
      ]
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'NotFound',
      component: () => import('@/views/NotFound.vue')
    }
  ]
})

// 路由守卫
router.beforeEach(async (to, from, next) => {
  const authStore = useAuthStore()
  
  // 未登录且页面非公开 → 跳转登录
  if (!to.meta.public && !authStore.isAuthenticated) {
    next('/login')
    return
  }
  
  // 已登录且访问公开页面（登录/注册） → 跳转首页
  if (to.meta.public && authStore.isAuthenticated) {
    next('/')
    return
  }
  
  // 管理员页面 → 验证角色
  if (to.meta.admin) {
    // 确保用户信息已加载
    if (!authStore.user) {
      await authStore.fetchUser()
    }
    if (!authStore.isAdmin) {
      next('/')
      return
    }
  }
  
  next()
})

export default router
