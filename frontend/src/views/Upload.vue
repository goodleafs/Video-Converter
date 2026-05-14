<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useVideoStore } from '@/stores/video'
import { useTaskStore } from '@/stores/task'
import { ElMessage } from 'element-plus'
import SparkMD5 from 'spark-md5'
import { uploadApi } from '@/api/upload'
import { taskApi } from '@/api/task'
import { storageApi } from '@/api/storage'

const POLL_INTERVAL = 2000   // 轮询间隔（毫秒）
const POLL_TIMEOUT = 300000  // 轮询超时（5分钟）

const transcoding = ref(false)

/** 轮询转码任务直到完成或失败 */
const pollTaskUntilDone = async (taskId) => {
  const deadline = Date.now() + POLL_TIMEOUT
  while (Date.now() < deadline) {
    const task = await taskApi.getTask(taskId)
    if (task.status === 'completed') return { success: true }
    if (task.status === 'failed')  return { success: false, error: task.error_log || '转码失败' }
    if (task.status === 'cancelled') return { success: false, error: '转码任务已取消' }
    await new Promise(r => setTimeout(r, POLL_INTERVAL))
  }
  return { success: false, error: '转码等待超时' }
}

const videoStore = useVideoStore()
const taskStore = useTaskStore()

const CHUNK_SIZE = 5 * 1024 * 1024 // 5MB分片

const uploadForm = reactive({
  outputFormat: 'mp4',
  resolution: '',
  videoCodec: 'libx264',
  audioCodec: 'aac',
  storageFolder: '',
  startConversion: true
})

const fileList = ref([])
const uploading = ref(false)
const uploadProgress = ref(0)

// MinIO 存储文件夹
const folderList = ref([])
const showNewFolderInline = ref(false)
const newFolderName = ref('')
const loadingFolders = ref(false)

/** 加载 MinIO 文件夹列表 */
const loadFolders = async () => {
  try {
    loadingFolders.value = true
    const res = await storageApi.listFolders()
    folderList.value = res.folders || []
  } catch (e) {
    // MinIO 不可用时不显示错误
    folderList.value = []
  } finally {
    loadingFolders.value = false
  }
}

/** 新建文件夹 */
const handleCreateFolder = async () => {
  const name = newFolderName.value.trim()
  if (!name) {
    ElMessage.warning('请输入文件夹名称')
    return
  }
  try {
    await storageApi.createFolder(name)
    ElMessage.success('文件夹创建成功')
    showNewFolderInline.value = false
    newFolderName.value = ''
    uploadForm.storageFolder = name
    await loadFolders()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '创建文件夹失败')
  }
}

onMounted(() => {
  loadFolders()
})

const formatOptions = [
  { label: 'MP4', value: 'mp4' },
  { label: 'WebM', value: 'webm' },
  { label: 'MOV', value: 'mov' },
  { label: 'AVI', value: 'avi' },
  { label: 'MKV', value: 'mkv' }
]

const resolutionOptions = [
  { label: '原始分辨率', value: '' },
  { label: '360p', value: '360p' },
  { label: '480p', value: '480p' },
  { label: '720p', value: '720p' },
  { label: '1080p', value: '1080p' }
]

/** 各封装格式支持的编码格式 */
const codecMap = {
  mp4: {
    video: [
      { label: 'H.264', value: 'libx264' },
      { label: 'H.265', value: 'libx265' },
    ],
    audio: [
      { label: 'AAC', value: 'aac' },
      { label: 'MP3', value: 'mp3' },
    ]
  },
  webm: {
    video: [
      { label: 'VP9', value: 'libvpx-vp9' },
      { label: 'VP8', value: 'libvpx' },
    ],
    audio: [
      { label: 'Opus', value: 'libopus' },
    ]
  },
  mov: {
    video: [
      { label: 'H.264', value: 'libx264' },
      { label: 'H.265', value: 'libx265' },
    ],
    audio: [
      { label: 'AAC', value: 'aac' },
      { label: 'MP3', value: 'mp3' },
    ]
  },
  avi: {
    video: [
      { label: 'H.264', value: 'libx264' },
      { label: 'MPEG-4', value: 'mpeg4' },
    ],
    audio: [
      { label: 'MP3', value: 'mp3' },
      { label: 'AAC', value: 'aac' },
    ]
  },
  mkv: {
    video: [
      { label: 'H.264', value: 'libx264' },
      { label: 'H.265', value: 'libx265' },
      { label: 'VP9', value: 'libvpx-vp9' },
    ],
    audio: [
      { label: 'AAC', value: 'aac' },
      { label: 'MP3', value: 'mp3' },
      { label: 'Opus', value: 'libopus' },
    ]
  }
}

/** 当前输出格式对应的视频编码选项 */
const videoCodecOptions = computed(() => codecMap[uploadForm.outputFormat]?.video || [])
/** 当前输出格式对应的音频编码选项 */
const audioCodecOptions = computed(() => codecMap[uploadForm.outputFormat]?.audio || [])

/** 输出格式改变时，自动选择默认编码 */
const onFormatChange = (fmt) => {
  const opts = codecMap[fmt]
  if (opts) {
    uploadForm.videoCodec = opts.video[0]?.value || 'libx264'
    uploadForm.audioCodec = opts.audio[0]?.value || 'aac'
  }
}

const handleFileChange = (file) => {
  const isVideo = file.raw.type.startsWith('video/')
  if (!isVideo) {
    ElMessage.error('请上传视频文件')
    return false
  }
  
  const MAX_SIZE_GB = 10
  const isLtMaxSize = file.raw.size / 1024 / 1024 / 1024 < MAX_SIZE_GB
  if (!isLtMaxSize) {
    ElMessage.error(`视频大小不能超过${MAX_SIZE_GB}GB`)
    return false
  }
  
  return true
}

const calculateMD5 = (file) => {
  return new Promise((resolve) => {
    const spark = new SparkMD5.ArrayBuffer()
    const reader = new FileReader()
    reader.onload = (e) => {
      spark.append(e.target.result)
      resolve(spark.end())
    }
    reader.readAsArrayBuffer(file)
  })
}

const uploadFile = async (file) => {
  uploading.value = true
  uploadProgress.value = 0
  
  // 标记本次是否上传成功（用于最终提示）
  let uploadOk = false
  
  try {
    // 小文件直接上传
    if (file.size < CHUNK_SIZE) {
      console.log('[UPLOAD] 开始简单上传:', file.name, 'size=', file.size)
      try {
        const response = await uploadApi.simpleUpload(file.raw, uploadForm.storageFolder)
        console.log('[UPLOAD] 简单上传成功, 视频ID:', response.id)
        uploadOk = true
      } catch (apiError) {
        console.error('[UPLOAD] 简单上传API错误:', apiError.message, apiError.config?.url)
        throw apiError
      }
      
      if (uploadForm.startConversion) {
        console.log('开始创建转码任务...')
        const taskResponse = await taskStore.createTask({
          video_id: response.id,
          output_format: uploadForm.outputFormat,
          resolution: uploadForm.resolution || undefined,
          video_codec: uploadForm.videoCodec,
          audio_codec: uploadForm.audioCodec
        })
        console.log('转码任务创建成功:', taskResponse, '等待转码完成...')
        transcoding.value = true
        let result
        try {
          result = await pollTaskUntilDone(taskResponse.task_id)
        } catch (pollError) {
          console.error('轮询转码状态异常:', pollError)
          result = { success: false, error: pollError.message || '获取转码状态失败' }
        }
        transcoding.value = false
        if (result.success) {
          ElMessage.success('上传并转码完成')
        } else {
          ElMessage.warning(`上传成功，转码失败: ${result.error}`)
        }
      } else {
        ElMessage.success('上传成功')
      }
      return
    }
    
    // 大文件分片上传
    const chunks = Math.ceil(file.size / CHUNK_SIZE)
    console.log('[UPLOAD] 开始分片上传:', file.name, 'size=', file.size, 'chunks=', chunks)
    
    let initResponse
    try {
      initResponse = await uploadApi.initUpload({
        filename: file.name,
        file_size: file.size,
        content_type: file.raw.type,
        chunk_size: CHUNK_SIZE,
        storage_folder: uploadForm.storageFolder || undefined
      })
      console.log('[UPLOAD] 初始化成功, upload_id=', initResponse.upload_id)
    } catch (apiError) {
      console.error('[UPLOAD] 初始化API错误:', apiError.message, apiError.config?.url)
      throw apiError
    }
    const uploadId = initResponse.upload_id
    
    for (let i = 0; i < chunks; i++) {
      const start = i * CHUNK_SIZE
      const end = Math.min(start + CHUNK_SIZE, file.size)
      const chunk = file.raw.slice(start, end)
      try {
        await uploadApi.uploadChunk(uploadId, i, chunk)
        uploadProgress.value = Math.round(((i + 1) / chunks) * 100)
      } catch (chunkError) {
        console.error(`[UPLOAD] 分片 ${i} 上传失败:`, chunkError.message)
        throw chunkError
      }
    }
    
    console.log('完成上传，提交合并请求...')
    const completeResponse = await uploadApi.completeUpload({
      upload_id: uploadId,
      filename: file.name,
      chunks: chunks
    })
    console.log('合并完成, 视频ID:', completeResponse.id)
    uploadOk = true
    
    if (uploadForm.startConversion) {
      console.log('开始创建转码任务...')
      const taskResponse = await taskStore.createTask({
        video_id: completeResponse.id,
        output_format: uploadForm.outputFormat,
        resolution: uploadForm.resolution || undefined,
        video_codec: uploadForm.videoCodec,
        audio_codec: uploadForm.audioCodec
      })
      console.log('转码任务创建成功:', taskResponse, '等待转码完成...')
      transcoding.value = true
      let result
      try {
        result = await pollTaskUntilDone(taskResponse.task_id)
      } catch (pollError) {
        console.error('轮询转码状态异常:', pollError)
        result = { success: false, error: pollError.message || '获取转码状态失败' }
      }
      transcoding.value = false
      if (result.success) {
        ElMessage.success('上传并转码完成')
      } else {
        ElMessage.warning(`上传成功，转码失败: ${result.error}`)
      }
    } else {
      ElMessage.success('上传成功')
    }
  } catch (error) {
    console.error('操作异常:', error)
    if (!uploadOk) {
      ElMessage.error('上传失败')
    } else {
      console.warn('上传已完成但后续操作异常:', error.message)
    }
  } finally {
    uploading.value = false
    uploadProgress.value = 0
    transcoding.value = false
    fileList.value = []
  }
}

const handleUpload = async () => {
  if (fileList.value.length === 0) {
    ElMessage.warning('请选择要上传的视频')
    return
  }
  
  for (const file of fileList.value) {
    await uploadFile(file)
  }
}
</script>

<template>
  <div class="upload-page">
    <h1 class="page-title">上传视频</h1>
    
    <el-row :gutter="24">
      <el-col :span="16">
        <!-- MinIO 文件夹浏览器 -->
        <el-card class="folder-browser-card">
          <template #header>
            <div class="folder-browser-header">
              <span>MinIO 存储位置</span>
              <el-button size="small" @click="showNewFolderInline = !showNewFolderInline">
                {{ showNewFolderInline ? '取消' : '+ 新建文件夹' }}
              </el-button>
            </div>
          </template>
          
          <!-- 内联新建文件夹 -->
          <div v-if="showNewFolderInline" class="inline-new-folder">
            <el-input
              v-model="newFolderName"
              placeholder="输入文件夹名称"
              size="small"
              style="flex: 1;"
              @keyup.enter="handleCreateFolder"
            />
            <el-button type="primary" size="small" @click="handleCreateFolder">创建</el-button>
          </div>
          
          <!-- 文件夹列表 -->
          <div class="folder-grid" v-loading="loadingFolders">
            <div
              v-for="f in folderList"
              :key="f.name"
              class="folder-item"
              :class="{ active: uploadForm.storageFolder === f.name }"
              @click="uploadForm.storageFolder = (uploadForm.storageFolder === f.name ? '' : f.name)"
            >
              <div class="folder-icon">
                <svg width="40" height="40" viewBox="0 0 24 24" fill="#f7d44a">
                  <path d="M20 6h-8l-2-2H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2zm0 12H4V6h5.17l2 2H20v10z"/>
                </svg>
              </div>
              <div class="folder-name" :title="f.name">{{ f.name }}</div>
            </div>
            <div v-if="!loadingFolders && folderList.length === 0" class="folder-empty">
              <span>暂无文件夹，点击上方按钮创建</span>
            </div>
          </div>
        </el-card>
        
        <!-- 文件上传区 -->
        <el-card style="margin-top: 16px;">
          <el-upload
            v-model:file-list="fileList"
            drag
            multiple
            :auto-upload="false"
            :on-change="handleFileChange"
            accept="video/*"
            class="upload-area"
          >
            <el-icon class="el-icon--upload"><upload-filled /></el-icon>
            <div class="el-upload__text">
              拖拽视频文件到此处或 <em>点击上传</em>
            </div>
            <template #tip>
              <div class="el-upload__tip">
                支持 mp4, webm, mov, avi 等格式，单个文件最大2GB
              </div>
            </template>
          </el-upload>
          
          <!-- 上传 / 转码 进度 -->
          <div v-if="uploading || transcoding" class="upload-progress">
            <el-progress
              :percentage="transcoding ? 100 : uploadProgress"
              :stroke-width="20"
              :status="transcoding ? 'warning' : 'active'"
              :indeterminate="transcoding"
            />
            <p class="progress-text">{{ transcoding ? '正在转码中...' : `正在上传... ${uploadProgress}%` }}</p>
          </div>
        </el-card>
      </el-col>
      
      <el-col :span="8">
        <el-card title="转码设置">
          <template #header>
            <span>转码设置</span>
          </template>
          
          <el-form :model="uploadForm" label-position="top">
            <el-form-item label="输出格式">
              <el-select v-model="uploadForm.outputFormat" style="width: 100%" @change="onFormatChange">
                <el-option
                  v-for="opt in formatOptions"
                  :key="opt.value"
                  :label="opt.label"
                  :value="opt.value"
                />
              </el-select>
            </el-form-item>
            
            <el-form-item label="视频编码">
              <el-select v-model="uploadForm.videoCodec" style="width: 100%">
                <el-option
                  v-for="opt in videoCodecOptions"
                  :key="opt.value"
                  :label="opt.label"
                  :value="opt.value"
                />
              </el-select>
            </el-form-item>
            
            <el-form-item label="音频编码">
              <el-select v-model="uploadForm.audioCodec" style="width: 100%">
                <el-option
                  v-for="opt in audioCodecOptions"
                  :key="opt.value"
                  :label="opt.label"
                  :value="opt.value"
                />
              </el-select>
            </el-form-item>
            
            <el-form-item label="分辨率">
              <el-select v-model="uploadForm.resolution" style="width: 100%" clearable>
                <el-option
                  v-for="opt in resolutionOptions"
                  :key="opt.value"
                  :label="opt.label"
                  :value="opt.value"
                />
              </el-select>
            </el-form-item>
            
            <el-form-item>
              <el-checkbox v-model="uploadForm.startConversion">
                上传完成后自动开始转码
              </el-checkbox>
            </el-form-item>
          </el-form>
          
          <el-button
            type="primary"
            size="large"
            style="width: 100%; margin-top: 20px;"
            :loading="uploading"
            @click="handleUpload"
          >
            开始上传
          </el-button>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<style scoped>
.page-title {
  margin-bottom: 24px;
  color: #303133;
}

.upload-area {
  width: 100%;
}

.upload-area :deep(.el-upload-dragger) {
  width: 100%;
  height: 300px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
}

.upload-progress {
  margin-top: 20px;
  padding: 20px;
  background: #f5f7fa;
  border-radius: 8px;
}

.progress-text {
  text-align: center;
  margin-top: 12px;
  color: #606266;
}

/* 文件夹浏览器 */
.folder-browser-card {
  margin-bottom: 0;
}

.folder-browser-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.inline-new-folder {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.folder-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  min-height: 60px;
}

.folder-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  width: 80px;
  padding: 8px 4px;
  border-radius: 6px;
  cursor: pointer;
  transition: background 0.15s;
  user-select: none;
}

.folder-item:hover {
  background: #e6f7ff;
}

.folder-item.active {
  background: #bae7ff;
  outline: 2px solid #1890ff;
  outline-offset: -2px;
}

.folder-icon {
  width: 40px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.folder-name {
  font-size: 12px;
  color: #303133;
  text-align: center;
  word-break: break-all;
  line-height: 1.3;
  max-width: 72px;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.folder-empty {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #909399;
  font-size: 13px;
  min-height: 60px;
}
</style>
