<script setup>
import { ref, onMounted } from 'vue'
import { useVideoStore } from '@/stores/video'
import { useTaskStore } from '@/stores/task'
import { VideoPlay, Document, List, CircleCheck } from '@element-plus/icons-vue'

const videoStore = useVideoStore()
const taskStore = useTaskStore()

const stats = ref({
  totalVideos: 0,
  completedTasks: 0,
  pendingTasks: 0,
  processingTasks: 0
})

const recentVideos = ref([])

onMounted(async () => {
  // 加载视频列表
  await videoStore.fetchVideos({ page_size: 5 })
  recentVideos.value = videoStore.videos.slice(0, 5)
  
  // 加载任务统计
  await taskStore.fetchTasks()
  
  stats.value = {
    totalVideos: videoStore.totalCount,
    completedTasks: taskStore.completedTasks.length,
    pendingTasks: taskStore.pendingTasks.length,
    processingTasks: taskStore.tasks.filter(t => t.status === 'processing').length
  }
})
</script>

<template>
  <div class="dashboard">
    <h1 class="page-title">概览</h1>
    
    <!-- 统计卡片 -->
    <el-row :gutter="20" class="stats-row">
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-icon" style="background: #409EFF;">
            <el-icon :size="32"><VideoPlay /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ stats.totalVideos }}</div>
            <div class="stat-label">视频总数</div>
          </div>
        </el-card>
      </el-col>
      
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-icon" style="background: #67C23A;">
            <el-icon :size="32"><CircleCheck /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ stats.completedTasks }}</div>
            <div class="stat-label">已完成任务</div>
          </div>
        </el-card>
      </el-col>
      
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-icon" style="background: #E6A23C;">
            <el-icon :size="32"><List /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ stats.pendingTasks }}</div>
            <div class="stat-label">待处理任务</div>
          </div>
        </el-card>
      </el-col>
      
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-icon" style="background: #909399;">
            <el-icon :size="32"><Document /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ stats.processingTasks }}</div>
            <div class="stat-label">处理中</div>
          </div>
        </el-card>
      </el-col>
    </el-row>
    
    <!-- 功能说明 -->
    <el-card class="features-card">
      <template #header>
        <div class="card-header">
          <span>系统功能说明</span>
        </div>
      </template>
      
      <el-row :gutter="20">
        <el-col :span="8">
          <div class="feature-item">
            <div class="feature-icon" style="background: #409EFF;">
              <el-icon :size="24"><Upload /></el-icon>
            </div>
            <div class="feature-content">
              <h4>视频上传</h4>
              <p>支持大文件分片上传，可自定义存储文件夹。上传完成后自动进入待转码状态。</p>
            </div>
          </div>
        </el-col>
        
        <el-col :span="8">
          <div class="feature-item">
            <div class="feature-icon" style="background: #67C23A;">
              <el-icon :size="24"><Refresh /></el-icon>
            </div>
            <div class="feature-content">
              <h4>视频转码</h4>
              <p>基于 FFmpeg，支持 MP4、WebM、MOV、AVI、MKV 等格式互转，可选 360p~2160p 分辨率。</p>
            </div>
          </div>
        </el-col>
        
        <el-col :span="8">
          <div class="feature-item">
            <div class="feature-icon" style="background: #E6A23C;">
              <el-icon :size="24"><VideoPlay /></el-icon>
            </div>
            <div class="feature-content">
              <h4>视频播放</h4>
              <p>使用 Video.js 播放器，支持进度拖动、倍速播放，自动适配网络带宽。</p>
            </div>
          </div>
        </el-col>
        
        <el-col :span="8">
          <div class="feature-item">
            <div class="feature-icon" style="background: #F56C6C;">
              <el-icon :size="24"><Folder /></el-icon>
            </div>
            <div class="feature-content">
              <h4>文件夹管理</h4>
              <p>支持创建多层文件夹结构，可对视频进行归类整理，方便快速查找。</p>
            </div>
          </div>
        </el-col>
        
        <el-col :span="8">
          <div class="feature-item">
            <div class="feature-icon" style="background: #8B5CF6;">
              <el-icon :size="24"><User /></el-icon>
            </div>
            <div class="feature-content">
              <h4>用户管理</h4>
              <p>超级管理员可创建、编辑、删除用户，重置密码。普通用户仅能使用视频相关功能。</p>
            </div>
          </div>
        </el-col>
        
        <el-col :span="8">
          <div class="feature-item">
            <div class="feature-icon" style="background: #606266;">
              <el-icon :size="24"><Setting /></el-icon>
            </div>
            <div class="feature-content">
              <h4>系统配置</h4>
              <p>Web 界面管理数据库、Redis、MinIO、Celery 等配置项，支持服务连接测试。</p>
            </div>
          </div>
        </el-col>
      </el-row>
    </el-card>
    
    <!-- 最近视频 -->
    <el-card class="recent-videos">
      <template #header>
        <div class="card-header">
          <span>最近上传的视频</span>
          <el-button text @click="$router.push('/videos')">查看全部</el-button>
        </div>
      </template>
      
      <el-table :data="recentVideos" style="width: 100%">
        <el-table-column prop="original_name" label="文件名" min-width="200" />
        <el-table-column label="状态" width="120">
          <template #default="{ row }">
            <el-tag :type="row.status === 'completed' ? 'success' : row.status === 'processing' ? 'warning' : 'info'">
              {{ row.status === 'completed' ? '已完成' : row.status === 'processing' ? '处理中' : '待处理' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="格式" width="100">
          <template #default="{ row }">
            {{ row.output_format || row.original_name.split('.').pop() }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button 
              v-if="row.status === 'completed'" 
              link 
              type="primary"
              @click="$router.push(`/player/${row.id}`)"
            >
              播放
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<style scoped>
.page-title {
  margin-bottom: 24px;
  color: #303133;
}

.stats-row {
  margin-bottom: 24px;
}

.stat-card {
  display: flex;
  align-items: center;
  padding: 20px;
}

.stat-icon {
  width: 64px;
  height: 64px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  margin-right: 16px;
}

.stat-value {
  font-size: 28px;
  font-weight: 600;
  color: #303133;
  line-height: 1;
}

.stat-label {
  font-size: 14px;
  color: #909399;
  margin-top: 8px;
}

.features-card {
  margin-top: 24px;
}

.feature-item {
  display: flex;
  align-items: flex-start;
  padding: 16px;
  border-radius: 8px;
  transition: background-color 0.2s;
  margin-bottom: 4px;
}

.feature-item:hover {
  background-color: #f5f7fa;
}

.feature-icon {
  width: 44px;
  height: 44px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  flex-shrink: 0;
  margin-right: 12px;
}

.feature-content h4 {
  margin: 0 0 4px 0;
  font-size: 15px;
  color: #303133;
  font-weight: 600;
}

.feature-content p {
  margin: 0;
  font-size: 13px;
  color: #909399;
  line-height: 1.5;
}

.recent-videos {
  margin-top: 24px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
