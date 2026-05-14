import axios from 'axios'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'

// 创建axios实例
const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json'
  }
})

// 请求拦截器
api.interceptors.request.use(
  (config) => {
    const authStore = useAuthStore()
    if (authStore.token) {
      config.headers.Authorization = `Bearer ${authStore.token}`
    }
    // FormData 请求必须删除 Content-Type，让浏览器自动设置 multipart boundary
    if (config.data instanceof FormData) {
      delete config.headers['Content-Type']
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// 响应拦截器
api.interceptors.response.use(
  (response) => {
    return response.data
  },
  async (error) => {
    const { response, config } = error
    
    // 如果是刷新token接口本身返回401，直接跳转到登录页
    if (response?.status === 401 && config.url === '/auth/refresh') {
      const authStore = useAuthStore()
      authStore.logout()
      window.location.href = '/login'
      return Promise.reject(error)
    }
    
    // 如果是其他接口返回401，尝试刷新token
    if (response?.status === 401) {
      const authStore = useAuthStore()
      
      // 如果没有refresh_token，直接跳转到登录页
      if (!authStore.refreshToken) {
        authStore.logout()
        window.location.href = '/login'
        return Promise.reject(error)
      }
      
      // 尝试刷新token
      try {
        await authStore.refreshToken()
        // 重试原请求
        return api(error.config)
      } catch {
        authStore.logout()
        window.location.href = '/login'
      }
    }
    
    // 不要在这里显示错误消息，让调用方处理
    return Promise.reject(error)
  }
)

export default api
