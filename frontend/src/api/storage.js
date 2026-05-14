import api from '@/utils/request'

export const storageApi = {
  // 列出 MinIO 存储文件夹
  listFolders() {
    return api.get('/storage/folders')
  },

  // 创建 MinIO 存储文件夹
  createFolder(name) {
    return api.post('/storage/folders', { name })
  }
}
