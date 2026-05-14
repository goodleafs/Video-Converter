<script setup>
import { ref, onMounted, computed } from 'vue'
import { useTaskStore } from '@/stores/task'
import { ElMessage, ElMessageBox } from 'element-plus'

const taskStore = useTaskStore()

const loading = computed(() => taskStore.loading)
const tasks = computed(() => taskStore.tasks)

const activeTab = ref('all')

const filteredTasks = computed(() => {
  if (activeTab.value === 'pending') {
    return tasks.value.filter(t => t.status === 'pending')
  } else if (activeTab.value === 'processing') {
    return tasks.value.filter(t => t.status === 'processing')
  } else if (activeTab.value === 'completed') {
    return tasks.value.filter(t => t.status === 'completed')
  }
  return tasks.value
})

onMounted(() => {
  taskStore.fetchTasks()
  
  // 定时刷新
  const interval = setInterval(() => {
    taskStore.fetchTasks()
  }, 30000)
  
  return () => clearInterval(interval)
})

const getStatusType = (status) => {
  const types = {
    pending: 'info',
    processing: 'warning',
    completed: 'success',
    failed: 'danger',
    cancelled: 'info'
  }
  return types[status] || 'info'
}

const getStatusText = (status) => {
  const texts = {
    pending: '待处理',
    processing: '处理中',
    completed: '已完成',
    failed: '失败',
    cancelled: '已取消'
  }
  return texts[status] || status
}

const handleCancel = async (task) => {
  try {
    await ElMessageBox.confirm('确定要取消这个转码任务吗？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    
    await taskStore.cancelTask(task.id)
    ElMessage.success('任务已取消')
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('取消失败')
    }
  }
}

const handleDelete = async (task) => {
  try {
    await ElMessageBox.confirm('确定要删除这个任务记录吗？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    
    await taskStore.deleteTask(task.id)
    ElMessage.success('删除成功')
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}
</script>

<template>
  <div class="tasks-page">
    <div class="page-header">
      <h1 class="page-title">转码任务</h1>
      <el-button @click="taskStore.fetchTasks()">
        <el-icon><Refresh /></el-icon>刷新
      </el-button>
    </div>
    
    <el-card>
      <el-tabs v-model="activeTab">
        <el-tab-pane label="全部" name="all" />
        <el-tab-pane label="待处理" name="pending" />
        <el-tab-pane label="处理中" name="processing" />
        <el-tab-pane label="已完成" name="completed" />
      </el-tabs>
      
      <el-table :data="filteredTasks" v-loading="loading" style="width: 100%">
        <el-table-column prop="video.original_name" label="视频文件" min-width="200" show-overflow-tooltip />
        
        <el-table-column label="输出格式" width="100">
          <template #default="{ row }">
            <el-tag>{{ row.output_format.toUpperCase() }}</el-tag>
          </template>
        </el-table-column>
        
        <el-table-column label="分辨率" width="120">
          <template #default="{ row }">
            {{ row.resolution || '原始' }}
          </template>
        </el-table-column>
        
        <el-table-column label="进度" width="200">
          <template #default="{ row }">
            <el-progress
              :percentage="row.progress"
              :status="row.status === 'completed' ? 'success' : row.status === 'failed' ? 'exception' : ''"
            />
          </template>
        </el-table-column>
        
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="getStatusType(row.status)">
              {{ getStatusText(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        
        <el-table-column label="创建时间" width="180">
          <template #default="{ row }">
            {{ new Date(row.created_at).toLocaleString() }}
          </template>
        </el-table-column>
        
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="row.status === 'pending' || row.status === 'processing'"
              link
              type="warning"
              @click="handleCancel(row)"
            >
              取消
            </el-button>
            <el-button link type="danger" @click="handleDelete(row)">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      
      <el-empty v-if="filteredTasks.length === 0 && !loading" description="暂无任务" />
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
</style>
