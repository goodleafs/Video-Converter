import api from '@/utils/request'

export const authApi = {
  // 注册
  register(data) {
    return api.post('/auth/register', data)
  },
  
  // 登录
  login(data) {
    return api.post('/auth/login', data)
  },
  
  // 刷新token
  refreshToken(refreshToken) {
    return api.post('/auth/refresh', { refresh_token: refreshToken })
  },
  
  // 获取当前用户
  getMe() {
    return api.get('/auth/me')
  },
  
  // 登出
  logout() {
    return api.post('/auth/logout')
  }
}
