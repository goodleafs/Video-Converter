import api from '@/utils/request'

export const taskApi = {
  // 创建转码任务
  createTask(data) {
    return api.post('/tasks/convert', data)
  },
  
  // 获取任务列表
  getTasks(params = {}) {
    return api.get('/tasks', { params })
  },
  
  // 获取任务详情
  getTask(id) {
    return api.get(`/tasks/${id}`)
  },
  
  // 取消任务
  cancelTask(id) {
    return api.post(`/tasks/${id}/cancel`)
  },
  
  // 删除任务
  deleteTask(id) {
    return api.delete(`/tasks/${id}`)
  }
}
