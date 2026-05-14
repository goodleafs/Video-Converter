<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useVideoStore } from '@/stores/video'
import videojs from 'video.js'
import 'video.js/dist/video-js.css'
import { ElMessage } from 'element-plus'

const route = useRoute()
const router = useRouter()
const videoStore = useVideoStore()

const videoId = route.params.id
const video = ref(null)
const playUrl = ref('')
const player = ref(null)
const videoRef = ref(null)

onMounted(async () => {
  try {
    // 获取视频信息
    video.value = await videoStore.fetchVideo(videoId)
    
    // 获取播放链接
    const response = await videoStore.getPlayUrl(videoId)
    playUrl.value = response.play_url
    
    // 初始化播放器
    player.value = videojs(videoRef.value, {
      autoplay: true,
      controls: true,
      fluid: true,
      sources: [{
        src: playUrl.value,
        type: `video/${response.type || 'mp4'}`
      }]
    })
  } catch (error) {
    ElMessage.error('加载视频失败')
    router.push('/videos')
  }
})

onUnmounted(() => {
  if (player.value) {
    player.value.dispose()
  }
})

const goBack = () => {
  router.back()
}
</script>

<template>
  <div class="player-page">
    <div class="page-header">
      <el-button link @click="goBack">
        <el-icon><ArrowLeft /></el-icon>返回
      </el-button>
      <h2 class="video-title">{{ video?.original_name }}</h2>
    </div>
    
    <el-card class="player-card">
      <div class="video-container">
        <video
          ref="videoRef"
          class="video-js vjs-big-play-centered vjs-theme-city"
        ></video>
      </div>
      
      <div class="video-info" v-if="video">
        <el-descriptions :column="3" border>
          <el-descriptions-item label="文件名">{{ video.original_name }}</el-descriptions-item>
          <el-descriptions-item label="时长">{{ video.duration ? video.duration + '秒' : '-' }}</el-descriptions-item>
          <el-descriptions-item label="大小">{{ video.file_size ? (video.file_size / 1024 / 1024).toFixed(2) + ' MB' : '-' }}</el-descriptions-item>
          <el-descriptions-item label="分辨率">{{ video.width && video.height ? `${video.width}x${video.height}` : '-' }}</el-descriptions-item>
          <el-descriptions-item label="格式">{{ video.output_format || video.original_name.split('.').pop() }}</el-descriptions-item>
          <el-descriptions-item label="编码">{{ video.codec || '-' }}</el-descriptions-item>
        </el-descriptions>
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.player-page {
  max-width: 1200px;
  margin: 0 auto;
}

.page-header {
  display: flex;
  align-items: center;
  margin-bottom: 24px;
  gap: 16px;
}

.video-title {
  margin: 0;
  font-size: 20px;
  color: #303133;
}

.player-card {
  background: #000;
}

.video-container {
  width: 100%;
}

.video-container :deep(.video-js) {
  width: 100%;
}

/* video.js fluid 模式下自动根据视频实际宽高比设置容器高度 */
.video-container :deep(.video-js.vjs-fluid) {
  position: relative;
  max-height: 80vh;
}

.video-info {
  margin-top: 24px;
  padding: 20px;
  background: white;
  border-radius: 8px;
}
</style>
