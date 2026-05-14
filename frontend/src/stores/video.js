import { ref, computed } from 'vue'
import { defineStore } from 'pinia'
import { videoApi } from '@/api/video'
import { taskApi } from '@/api/task'

export const useVideoStore = defineStore('video', () => {
  // State
  const videos = ref([])
  const currentVideo = ref(null)
  const loading = ref(false)
  const pagination = ref({
    page: 1,
    pageSize: 20,
    total: 0
  })

  // Getters
  const videoList = computed(() => videos.value)
  const totalCount = computed(() => pagination.value.total)

  // Actions
  const fetchVideos = async (params = {}) => {
    loading.value = true
    try {
      const response = await videoApi.getVideos({
        page: pagination.value.page,
        page_size: pagination.value.pageSize,
        ...params
      })
      videos.value = response.items
      pagination.value.total = response.total
      return response
    } finally {
      loading.value = false
    }
  }

  const fetchVideo = async (id) => {
    loading.value = true
    try {
      const response = await videoApi.getVideo(id)
      currentVideo.value = response
      return response
    } finally {
      loading.value = false
    }
  }

  const updateVideo = async (id, data) => {
    const response = await videoApi.updateVideo(id, data)
    const index = videos.value.findIndex(v => v.id === id)
    if (index !== -1) {
      videos.value[index] = { ...videos.value[index], ...response }
    }
    return response
  }

  const deleteVideo = async (id) => {
    await videoApi.deleteVideo(id)
    videos.value = videos.value.filter(v => v.id !== id)
    pagination.value.total--
  }

  const getPlayUrl = async (id) => {
    return await videoApi.getPlayUrl(id)
  }

  const getDownloadUrl = async (id) => {
    return await videoApi.getDownloadUrl(id)
  }

  const startTranscode = async (videoId, options = {}) => {
    const data = {
      video_id: videoId,
      output_format: options.output_format || 'mp4',
      resolution: options.resolution || undefined,
      video_codec: options.video_codec || 'libx264',
      audio_codec: options.audio_codec || 'aac',
      bitrate: options.bitrate || undefined
    }
    return await taskApi.createTask(data)
  }

  const setPage = (page) => {
    pagination.value.page = page
  }

  return {
    videos,
    currentVideo,
    loading,
    pagination,
    videoList,
    totalCount,
    fetchVideos,
    fetchVideo,
    updateVideo,
    deleteVideo,
    getPlayUrl,
    getDownloadUrl,
    startTranscode,
    setPage
  }
})
