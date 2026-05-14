import api from '@/utils/request'

export const videoApi = {
  // 获取视频列表
  getVideos(params = {}) {
    return api.get('/videos', { params })
  },
  
  // 获取视频详情
  getVideo(id) {
    return api.get(`/videos/${id}`)
  },
  
  // 更新视频
  updateVideo(id, data) {
    return api.put(`/videos/${id}`, data)
  },
  
  // 删除视频
  deleteVideo(id) {
    return api.delete(`/videos/${id}`)
  },
  
  // 获取播放链接
  getPlayUrl(id) {
    return api.get(`/videos/${id}/play`)
  },
  
  // 获取下载链接
  getDownloadUrl(id) {
    return api.get(`/videos/${id}/download`)
  }
}
