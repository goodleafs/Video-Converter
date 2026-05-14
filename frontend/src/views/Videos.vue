<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useVideoStore } from '@/stores/video'
import { ElMessage, ElMessageBox } from 'element-plus'
import { formatFileSize, formatDuration } from '@/utils/format'
import { taskApi } from '@/api/task'

const router = useRouter()
const videoStore = useVideoStore()

const loading = computed(() => videoStore.loading)
const videos = computed(() => videoStore.videoList)
const pagination = computed(() => videoStore.pagination)

const searchQuery = ref('')
const statusFilter = ref('')

const fetchData = async () => {
  await videoStore.fetchVideos({
    search: searchQuery.value,
    status: statusFilter.value
  })
}

onMounted(() => {
  fetchData()
})

const handleSearch = () => {
  videoStore.setPage(1)
  fetchData()
}

const handlePageChange = (page) => {
  videoStore.setPage(page)
  fetchData()
}

const handlePlay = (video) => {
  router.push(`/player/${video.id}`)
}

const handleDownload = async (video) => {
  try {
    const response = await videoStore.getDownloadUrl(video.id)
    window.open(response.download_url, '_blank')
  } catch (error) {
    ElMessage.error('获取下载链接失败')
  }
}

const handleDelete = async (video) => {
  try {
    await ElMessageBox.confirm('确定要删除这个视频吗？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    
    await videoStore.deleteVideo(video.id)
    ElMessage.success('删除成功')
    fetchData()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

const copyPlayUrl = async (video) => {
  let url = video.output_url
  if (!url) {
    try {
      const response = await videoStore.getPlayUrl(video.id)
      url = response.play_url
    } catch (error) {
      ElMessage.error('获取播放地址失败')
      return
    }
  }
  try {
    await navigator.clipboard.writeText(url)
    ElMessage.success('播放地址已复制')
  } catch {
    ElMessage.error('复制失败，请手动复制')
  }
}

const handleStartTranscode = async (video) => {
  try {
    const result = await videoStore.startTranscode(video.id)
    console.log('Transcode result:', result)
    if (result && result.task_id) {
      ElMessage.info('转码任务已提交，等待完成...')
      // 轮询转码状态
      const deadline = Date.now() + 300000
      while (Date.now() < deadline) {
        await new Promise(r => setTimeout(r, 2000))
        const task = await taskApi.getTask(result.task_id)
        if (task.status === 'completed') {
          ElMessage.success('转码完成')
          fetchData()
          return
        }
        if (task.status === 'failed') {
          ElMessage.error(`转码失败: ${task.error_log || '未知错误'}`)
          fetchData()
          return
        }
      }
      ElMessage.warning('转码仍在进行中，请稍后查看状态')
      fetchData()
    }
  } catch (error) {
      console.error('Transcode error:', error)
      const msg = error.response?.data?.detail || error.message || '创建转码任务失败'
      ElMessage.error(msg)
      fetchData()
    }
}
</script>

<template>
  <div class="videos-page">
    <div class="page-header">
      <h1 class="page-title">视频管理</h1>
      <el-button type="primary" @click="$router.push('/upload')">
        <el-icon><Plus /></el-icon>上传视频
      </el-button>
    </div>
    
    <!-- 筛选栏 -->
    <el-card class="filter-card">
      <el-row :gutter="20">
        <el-col :span="8">
          <el-input
            v-model="searchQuery"
            placeholder="搜索视频"
            clearable
            @keyup.enter="handleSearch"
          >
            <template #append>
              <el-button @click="handleSearch">
                <el-icon><Search /></el-icon>
              </el-button>
            </template>
          </el-input>
        </el-col>
        <el-col :span="6">
          <el-select v-model="statusFilter" placeholder="状态筛选" clearable @change="handleSearch">
            <el-option label="全部" value="" />
            <el-option label="已完成" value="completed" />
            <el-option label="处理中" value="processing" />
            <el-option label="待处理" value="pending" />
          </el-select>
        </el-col>
      </el-row>
    </el-card>
    
    <!-- 视频列表 -->
    <el-card class="videos-card">
      <el-table :data="videos" v-loading="loading" style="width: 100%">
        <el-table-column prop="original_name" label="文件名" min-width="200" show-overflow-tooltip />
        
        <el-table-column label="时长" width="100">
          <template #default="{ row }">
            {{ row.duration ? formatDuration(row.duration) : '-' }}
          </template>
        </el-table-column>
        
        <el-table-column label="大小" width="100">
          <template #default="{ row }">
            {{ row.file_size ? formatFileSize(row.file_size) : '-' }}
          </template>
        </el-table-column>
        
        <el-table-column label="分辨率" width="120">
          <template #default="{ row }">
            {{ row.width && row.height ? `${row.width}x${row.height}` : '-' }}
          </template>
        </el-table-column>
        
        <el-table-column label="状态" width="120">
          <template #default="{ row }">
            <el-tag :type="row.status === 'completed' ? 'success' : row.status === 'processing' ? 'warning' : 'info'">
              {{ row.status === 'completed' ? '已完成' : row.status === 'processing' ? '处理中' : '待处理' }}
            </el-tag>
          </template>
        </el-table-column>
        
        <el-table-column label="创建时间" width="180">
          <template #default="{ row }">
            {{ new Date(row.created_at).toLocaleString() }}
          </template>
        </el-table-column>
        
        <el-table-column label="播放地址" min-width="280">
          <template #default="{ row }">
            <div v-if="row.status === 'completed'" class="play-url-cell">
              <el-input
                :model-value="row.output_url || '获取中...'"
                readonly
                size="small"
                class="url-input"
              >
                <template #append>
                  <el-button
                    size="small"
                    @click="copyPlayUrl(row)"
                    :title="'复制播放地址'"
                  >
                    <el-icon><CopyDocument /></el-icon>
                  </el-button>
                </template>
              </el-input>
            </div>
            <span v-else class="no-url">转码完成后显示</span>
          </template>
        </el-table-column>
        
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button 
              v-if="row.status === 'pending'"
              link 
              type="warning" 
              @click="handleStartTranscode(row)"
            >
              开始转码
            </el-button>
            <el-button 
              v-if="row.status === 'completed'"
              link 
              type="primary" 
              @click="handlePlay(row)"
            >
              播放
            </el-button>
            <el-button 
              v-if="row.status === 'completed'"
              link 
              type="success" 
              @click="handleDownload(row)"
            >
              下载
            </el-button>
            <el-button link type="danger" @click="handleDelete(row)">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      
      <!-- 分页 -->
      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.pageSize"
          :total="pagination.total"
          layout="total, prev, pager, next"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.page-title {
  margin: 0;
  color: #303133;
}

.filter-card {
  margin-bottom: 20px;
}

.videos-card {
  min-height: 500px;
}

.pagination-wrapper {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}

.play-url-cell {
  display: flex;
  align-items: center;
  gap: 4px;
}

.url-input {
  flex: 1;
}

.url-input :deep(.el-input__wrapper) {
  background-color: #f5f7fa;
}

.no-url {
  color: #909399;
  font-size: 13px;
}
</style>
