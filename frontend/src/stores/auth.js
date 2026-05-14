import { ref, computed } from 'vue'
import { defineStore } from 'pinia'
import { authApi } from '@/api/auth'
import Cookies from 'js-cookie'

export const useAuthStore = defineStore('auth', () => {
  // State
  const user = ref(null)
  const token = ref(Cookies.get('token') || '')
  const refreshToken = ref(Cookies.get('refreshToken') || '')
  const loading = ref(false)

  // Getters
  const isAuthenticated = computed(() => !!token.value)
  const isAdmin = computed(() => user.value?.role === 'superadmin')

  // Actions
  const setAuth = (authData) => {
    token.value = authData.access_token
    refreshToken.value = authData.refresh_token
    
    // 保存到cookie
    Cookies.set('token', authData.access_token, { expires: 1 }) // 1天
    Cookies.set('refreshToken', authData.refresh_token, { expires: 7 }) // 7天
  }

  const clearAuth = () => {
    user.value = null
    token.value = ''
    refreshToken.value = ''
    Cookies.remove('token')
    Cookies.remove('refreshToken')
  }

  const login = async (credentials) => {
    loading.value = true
    try {
      const response = await authApi.login(credentials)
      setAuth(response)
      // 登录成功后不需要立即获取用户信息，减少API调用
      // 等待下次页面加载时再获取
      return { success: true }
    } catch (error) {
      const message = error.response?.data?.detail || '登录失败，请检查用户名和密码'
      return { success: false, message }
    } finally {
      loading.value = false
    }
  }

  const register = async (data) => {
    loading.value = true
    try {
      await authApi.register(data)
      return { success: true }
    } catch (error) {
      const message = error.response?.data?.detail || '注册失败，请重试'
      return { success: false, message }
    } finally {
      loading.value = false
    }
  }

  const logout = async () => {
    try {
      await authApi.logout()
    } finally {
      clearAuth()
    }
  }

  const fetchUser = async () => {
    try {
      const response = await authApi.getMe()
      user.value = response
      return response
    } catch (error) {
      clearAuth()
      return null
    }
  }

  const refreshTokenAction = async () => {
    try {
      const response = await authApi.refreshToken(refreshToken.value)
      setAuth(response)
      return response
    } catch (error) {
      clearAuth()
      throw error
    }
  }

  const initAuth = async () => {
    if (token.value) {
      await fetchUser()
    }
  }

  return {
    user,
    token,
    refreshToken,
    loading,
    isAuthenticated,
    isAdmin,
    login,
    register,
    logout,
    fetchUser,
    refreshToken: refreshTokenAction,
    initAuth
  }
})
