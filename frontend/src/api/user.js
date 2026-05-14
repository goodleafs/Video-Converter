import api from '@/utils/request'

export const userApi = {
  // 获取用户列表
  getUsers(params = {}) {
    return api.get('/users', { params })
  },

  // 获取用户详情
  getUser(id) {
    return api.get(`/users/${id}`)
  },

  // 创建用户
  createUser(data) {
    return api.post('/users', data)
  },

  // 更新用户
  updateUser(id, data) {
    return api.put(`/users/${id}`, data)
  },

  // 删除用户
  deleteUser(id) {
    return api.delete(`/users/${id}`)
  },

  // 重置密码
  resetPassword(id, data) {
    return api.post(`/users/${id}/reset-password`, data)
  }
}
