import api from '@/utils/request'

export const uploadApi = {
  // 初始化上传
  initUpload(data) {
    return api.post('/upload/init', data)
  },
  
  // 上传分片
  uploadChunk(uploadId, chunkIndex, file) {
    const formData = new FormData()
    formData.append('file', file)
    return api.post('/upload/chunk', formData, {
      params: { upload_id: uploadId, chunk_index: chunkIndex },
      headers: {
        'Content-Type': undefined  // 让浏览器自动设置 multipart boundary
      }
    })
  },

  // 完成上传
  completeUpload(data) {
    return api.post('/upload/complete', data)
  },

  // 简单上传
  simpleUpload(file, storageFolder) {
    const formData = new FormData()
    formData.append('file', file)
    return api.post('/upload/simple', formData, {
      params: storageFolder ? { storage_folder: storageFolder } : undefined,
      headers: {
        'Content-Type': undefined  // 让浏览器自动设置 multipart boundary
      }
    })
  }
}
