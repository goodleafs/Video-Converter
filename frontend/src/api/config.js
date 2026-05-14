import api from '@/utils/request'

export const configApi = {
  // 获取系统配置
  getConfig() {
    return api.get('/config')
  },

  // 更新系统配置
  updateConfig(section, updates) {
    return api.put(`/config?section=${section}`, updates)
  },

  // 测试连接
  testConnections(config) {
    return api.post('/config/test', config)
  }
}
