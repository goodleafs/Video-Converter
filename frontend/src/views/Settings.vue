<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { configApi } from '@/api/config'

const loading = ref(false)
const saving = ref(false)
const testing = ref(false)
const activeTab = ref('app')

// 配置数据
const config = reactive({
  app: {
    debug: true,
    secret_key: '',
    cors_origins: '*'
  },
  database: {
    url: ''
  },
  redis: {
    url: ''
  },
  minio: {
    endpoint: '',
    access_key: '',
    secret_key: '',
    bucket_name: 'videos',
    use_ssl: false
  },
  celery: {
    broker_url: '',
    result_backend: ''
  },
  upload: {
    chunk_size: 5242880,
    max_size: 10737418240
  },
  ffmpeg: {
    ffmpeg_path: 'ffmpeg',
    ffprobe_path: 'ffprobe'
  }
})

// Redis/Celery 密码（从URL中解析出来单独显示）
const redisPassword = ref('')
const celeryBrokerPassword = ref('')
const celeryResultPassword = ref('')

// 解析 Redis URL，提取密码并返回不含密码的URL
const parseRedisUrl = (url) => {
  if (!url) return { url: '', password: '' }
  try {
    const urlObj = new URL(url)
    const password = urlObj.password || ''
    urlObj.password = ''
    if (!urlObj.username) urlObj.username = ''
    return { url: urlObj.toString(), password }
  } catch (e) {
    return { url, password: '' }
  }
}

// 将密码嵌入 Redis URL
const buildRedisUrl = (url, password) => {
  if (!url || !password) return url
  try {
    const urlObj = new URL(url)
    urlObj.password = password
    return urlObj.toString()
  } catch (e) {
    return url
  }
}

// 数据库配置引导
const activeDbType = ref('sqlite')

const dbExamples = [
  { type: 'sqlite', label: 'SQLite', url: 'sqlite:///./data/app.db', tag: 'info' },
  { type: 'mysql', label: 'MySQL', url: 'mysql://用户名:密码@127.0.0.1:3306/videoconverter', tag: 'warning' },
  { type: 'mysql', label: 'MySQL(远程)', url: 'mysql://用户名:密码@192.168.1.100:3306/videoconverter', tag: 'warning' },
  { type: 'postgresql', label: 'PostgreSQL', url: 'postgresql://用户名:密码@127.0.0.1:5432/videoconverter', tag: 'danger' },
  { type: 'postgresql', label: 'PostgreSQL(远程)', url: 'postgresql://用户名:密码@192.168.1.100:5432/videoconverter', tag: 'danger' },
]

const dbPlaceholder = computed(() => {
  const map = { sqlite: 'sqlite:///./data/app.db', mysql: 'mysql://user:pass@host:3306/dbname', postgresql: 'postgresql://user:pass@host:5432/dbname' }
  return map[activeDbType.value] || 'sqlite:///./data/app.db'
})

const isDbType = (type) => activeDbType.value === type

const setDbExample = (type) => {
  activeDbType.value = type
  const found = dbExamples.find(e => e.type === type)
  if (found) config.database.url = found.url
}

// 连接测试结果
const testResults = ref([])
const testDialogVisible = ref(false)

// 加载配置
const loadConfig = async () => {
  loading.value = true
  try {
    const response = await configApi.getConfig()
    if (response.success && response.config) {
      // 逐层合并配置，避免覆盖额外字段
      Object.keys(response.config).forEach(section => {
        if (config[section]) {
          Object.assign(config[section], response.config[section])
        }
      })

      // 解析Redis密码
      const redisParsed = parseRedisUrl(config.redis.url)
      config.redis.url = redisParsed.url
      redisPassword.value = redisParsed.password

      // 解析Celery密码
      const brokerParsed = parseRedisUrl(config.celery.broker_url)
      config.celery.broker_url = brokerParsed.url
      celeryBrokerPassword.value = brokerParsed.password

      const resultParsed = parseRedisUrl(config.celery.result_backend)
      config.celery.result_backend = resultParsed.url
      celeryResultPassword.value = resultParsed.password
    }
  } catch (error) {
    ElMessage.error('加载配置失败')
    console.error(error)
  } finally {
    loading.value = false
  }
}

// 保存配置
const saveConfig = async (section) => {
  saving.value = true
  try {
    const updates = { ...config[section] }

    // Redis/Celery 将密码嵌入URL后再保存
    if (section === 'redis') {
      updates.url = buildRedisUrl(updates.url, redisPassword.value)
    } else if (section === 'celery') {
      updates.broker_url = buildRedisUrl(updates.broker_url, celeryBrokerPassword.value)
      updates.result_backend = buildRedisUrl(updates.result_backend, celeryResultPassword.value)
    }

    const response = await configApi.updateConfig(section, updates)
    if (response.success) {
      ElMessage.success('配置保存成功')
      // 更新本地配置
      if (response.config) {
        Object.keys(response.config).forEach(sec => {
          if (config[sec]) {
            Object.assign(config[sec], response.config[sec])
          }
        })

        // 重新解析密码（后端返回的URL可能包含密码）
        const redisParsed = parseRedisUrl(config.redis.url)
        config.redis.url = redisParsed.url
        redisPassword.value = redisParsed.password

        const brokerParsed = parseRedisUrl(config.celery.broker_url)
        config.celery.broker_url = brokerParsed.url
        celeryBrokerPassword.value = brokerParsed.password

        const resultParsed = parseRedisUrl(config.celery.result_backend)
        config.celery.result_backend = resultParsed.url
        celeryResultPassword.value = resultParsed.password
      }
    }
  } catch (error) {
    ElMessage.error(error.response?.data?.detail?.message || '保存配置失败')
    console.error(error)
  } finally {
    saving.value = false
  }
}

// 测试连接
const testConnections = async () => {
  testing.value = true
  testResults.value = []
  try {
    // 构建带密码的测试配置
    const testConfig = JSON.parse(JSON.stringify(config))
    testConfig.redis.url = buildRedisUrl(testConfig.redis.url, redisPassword.value)
    testConfig.celery.broker_url = buildRedisUrl(testConfig.celery.broker_url, celeryBrokerPassword.value)
    testConfig.celery.result_backend = buildRedisUrl(testConfig.celery.result_backend, celeryResultPassword.value)

    const response = await configApi.testConnections(testConfig)
    testResults.value = response.results
    testDialogVisible.value = true
  } catch (error) {
    ElMessage.error('测试连接失败')
    console.error(error)
  } finally {
    testing.value = false
  }
}

// 格式化字节大小
const formatBytes = (bytes) => {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

onMounted(() => {
  loadConfig()
})
</script>

<template>
  <div class="settings-page">
    <div class="page-header">
      <h1 class="page-title">系统配置</h1>
      <el-button type="primary" :loading="testing" @click="testConnections">
        <el-icon><CircleCheck /></el-icon>
        测试连接
      </el-button>
    </div>

    <el-card v-loading="loading">
      <el-tabs v-model="activeTab" type="border-card">
        
        <!-- 应用配置 -->
        <el-tab-pane label="应用配置" name="app">
          <el-alert
            title="应用基础配置"
            type="info"
            :closable="false"
            show-icon
            style="margin-bottom: 20px;"
          >
            <p>调试模式：开启后会显示详细的错误信息，生产环境请关闭。</p>
            <p>密钥：用于JWT令牌签名，请务必设置强密码并妥善保管。</p>
            <p>CORS来源：允许访问后端的域名，* 表示允许所有来源（开发环境可用，生产环境建议限制）。</p>
          </el-alert>
          <el-form :model="config.app" label-width="150px">
            <el-form-item label="调试模式">
              <el-switch v-model="config.app.debug" />
            </el-form-item>
            
            <el-form-item label="密钥">
              <el-input v-model="config.app.secret_key" type="password" show-password />
            </el-form-item>
            
            <el-form-item label="CORS来源">
              <el-input v-model="config.app.cors_origins" placeholder="* 或 http://localhost:3000" />
            </el-form-item>
            
            <el-form-item>
              <el-button type="primary" :loading="saving" @click="saveConfig('app')">保存</el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- 数据库配置 -->
        <el-tab-pane label="数据库" name="database">
          <el-alert
            title="数据库连接配置"
            type="info"
            :closable="false"
            show-icon
            style="margin-bottom: 20px;"
          >
            <p>配置系统使用的数据库连接信息，修改后需要重启后端服务才能生效。</p>
          </el-alert>

          <!-- 数据库类型说明卡片 -->
          <el-row :gutter="16" style="margin-bottom: 20px;">
            <el-col :span="8">
              <el-card shadow="hover" class="db-card" :class="isDbType('sqlite') ? 'db-card-active' : ''" @click="setDbExample('sqlite')">
                <div class="db-card-header">
                  <el-icon :size="28" color="#909399"><Coffee /></el-icon>
                  <span class="db-card-title">SQLite</span>
                  <el-tag size="small" type="info">开发环境</el-tag>
                </div>
                <p class="db-card-desc">零配置，数据存储在本地文件。无需额外安装数据库服务。</p>
                <el-tag size="small" type="success" style="margin-top: 6px;">系统默认</el-tag>
              </el-card>
            </el-col>
            <el-col :span="8">
              <el-card shadow="hover" class="db-card" :class="isDbType('mysql') ? 'db-card-active' : ''" @click="setDbExample('mysql')">
                <div class="db-card-header">
                  <el-icon :size="28" color="#E6A23C"><Coin /></el-icon>
                  <span class="db-card-title">MySQL</span>
                  <el-tag size="small" type="warning">生产环境</el-tag>
                </div>
                <p class="db-card-desc">广泛使用的关系型数据库，性能稳定，适合生产部署。</p>
                <p class="db-card-hint">需要先安装 MySQL 服务并创建数据库</p>
              </el-card>
            </el-col>
            <el-col :span="8">
              <el-card shadow="hover" class="db-card" :class="isDbType('postgresql') ? 'db-card-active' : ''" @click="setDbExample('postgresql')">
                <div class="db-card-header">
                  <el-icon :size="28" color="#409EFF"><DataAnalysis /></el-icon>
                  <span class="db-card-title">PostgreSQL</span>
                  <el-tag size="small" type="danger">生产环境</el-tag>
                </div>
                <p class="db-card-desc">功能强大的开源关系型数据库，支持高级查询和数据完整性。</p>
                <p class="db-card-hint">需要先安装 PostgreSQL 服务并创建数据库</p>
              </el-card>
            </el-col>
          </el-row>

          <el-form :model="config.database" label-width="150px">
            <el-form-item label="数据库URL">
              <el-input
                v-model="config.database.url"
                :placeholder="dbPlaceholder"
              />
            </el-form-item>

            <el-form-item label="URL 格式参考">
              <div class="db-url-examples">
                <div
                  v-for="ex in dbExamples"
                  :key="ex.label"
                  class="db-url-item"
                  :class="{ 'db-url-item-active': ex.type === activeDbType }"
                  @click="config.database.url = ex.url"
                >
                  <el-tag :type="ex.tag" size="small" style="flex-shrink: 0;">{{ ex.label }}</el-tag>
                  <code class="db-url-code">{{ ex.url }}</code>
                </div>
              </div>
            </el-form-item>

            <el-form-item>
              <el-button type="primary" :loading="saving" @click="saveConfig('database')">保存</el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- Redis配置 -->
        <el-tab-pane label="Redis" name="redis">
          <el-alert
            title="Redis 缓存配置"
            type="info"
            :closable="false"
            show-icon
            style="margin-bottom: 20px;"
          >
            <p>Redis 用于存储上传会话信息（分片上传进度）和系统缓存。</p>
            <p>如果 Redis 不可用，系统会自动回退到内存存储（重启后会丢失数据）。</p>
            <p>建议在生产环境中配置 Redis 以保证数据持久性。</p>
          </el-alert>
          <el-form :model="config.redis" label-width="150px">
            <el-form-item label="Redis URL">
              <el-input v-model="config.redis.url" placeholder="redis://localhost:6379/1" />
            </el-form-item>
            
            <el-form-item label="密码">
              <el-input v-model="redisPassword" type="password" show-password placeholder="选填，如有密码请填写" />
            </el-form-item>
            
            <el-form-item>
              <el-button type="primary" :loading="saving" @click="saveConfig('redis')">保存</el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- MinIO配置 -->
        <el-tab-pane label="MinIO" name="minio">
          <el-alert
            title="MinIO 对象存储配置"
            type="info"
            :closable="false"
            show-icon
            style="margin-bottom: 20px;"
          >
            <p>MinIO 用于存储视频文件和缩略图，提供高性能的对象存储服务。</p>
            <p>如果 MinIO 不可用，系统会将文件保存到本地磁盘（uploads 目录）。</p>
            <p>配置完成后，视频播放和下载会优先使用 MinIO 预签名 URL。</p>
          </el-alert>
          <el-form :model="config.minio" label-width="150px">
            <el-form-item label="服务器地址">
              <el-input v-model="config.minio.endpoint" placeholder="192.168.1.242:9000" />
            </el-form-item>
            
            <el-form-item label="Access Key">
              <el-input v-model="config.minio.access_key" />
            </el-form-item>
            
            <el-form-item label="Secret Key">
              <el-input v-model="config.minio.secret_key" type="password" show-password />
            </el-form-item>
            
            <el-form-item label="Bucket名称">
              <el-input v-model="config.minio.bucket_name" />
            </el-form-item>
            
            <el-form-item label="使用SSL">
              <el-switch v-model="config.minio.use_ssl" />
            </el-form-item>
            
            <el-form-item>
              <el-button type="primary" :loading="saving" @click="saveConfig('minio')">保存</el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- Celery配置 -->
        <el-tab-pane label="Celery" name="celery">
          <el-alert
            title="Celery 异步任务队列配置"
            type="info"
            :closable="false"
            show-icon
            style="margin-bottom: 20px;"
          >
            <p>Celery 用于处理视频转码等耗时操作，避免阻塞主线程。</p>
            <p>Broker 用于传递任务消息，Result Backend 用于存储任务执行结果。</p>
            <p>通常使用 Redis 作为 Broker 和 Backend，修改后需要重启 Celery Worker。</p>
          </el-alert>
          <el-form :model="config.celery" label-width="150px">
            <el-form-item label="Broker URL">
              <el-input v-model="config.celery.broker_url" placeholder="redis://localhost:6379/0" />
            </el-form-item>
            
            <el-form-item label="Broker密码">
              <el-input v-model="celeryBrokerPassword" type="password" show-password placeholder="选填，如有密码请填写" />
            </el-form-item>
            
            <el-form-item label="Result Backend">
              <el-input v-model="config.celery.result_backend" placeholder="redis://localhost:6379/0" />
            </el-form-item>
            
            <el-form-item label="Result密码">
              <el-input v-model="celeryResultPassword" type="password" show-password placeholder="选填，如有密码请填写" />
            </el-form-item>
            
            <el-form-item>
              <el-button type="primary" :loading="saving" @click="saveConfig('celery')">保存</el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- 上传配置 -->
        <el-tab-pane label="上传配置" name="upload">
          <el-alert
            title="文件上传参数配置"
            type="info"
            :closable="false"
            show-icon
            style="margin-bottom: 20px;"
          >
            <p>分片大小：大文件上传时每个分片的大小。较小的值适用于网络不稳定的环境，较大的值可减少请求次数。</p>
            <p>最大上传大小：允许上传的单个文件最大容量。超过此限制的文件将被拒绝上传。</p>
            <p>注意：分片大小应小于或等于最大上传大小。</p>
          </el-alert>
          <el-form :model="config.upload" label-width="150px">
            <el-form-item label="分片大小">
              <el-input-number v-model="config.upload.chunk_size" :min="1048576" :max="104857600" />
              <span class="unit">{{ formatBytes(config.upload.chunk_size) }}</span>
            </el-form-item>
            
            <el-form-item label="最大上传大小">
              <el-input-number v-model="config.upload.max_size" :min="10485760" :max="107374182400" />
              <span class="unit">{{ formatBytes(config.upload.max_size) }}</span>
            </el-form-item>
            
            <el-form-item>
              <el-button type="primary" :loading="saving" @click="saveConfig('upload')">保存</el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- FFmpeg配置 -->
        <el-tab-pane label="FFmpeg" name="ffmpeg">
          <el-alert
            title="FFmpeg 视频处理工具配置"
            type="info"
            :closable="false"
            show-icon
            style="margin-bottom: 20px;"
          >
            <p>FFmpeg 是视频转码的核心工具，用于格式转换、分辨率调整、缩略图生成等。</p>
            <p>FFprobe 用于获取视频文件的元数据信息（时长、分辨率、编码等）。</p>
            <p>如果 FFmpeg 未安装在系统 PATH 中，需要填写完整路径（如 /usr/bin/ffmpeg 或 C:\ffmpeg\bin\ffmpeg.exe）。</p>
          </el-alert>
          <el-form :model="config.ffmpeg" label-width="150px">
            <el-form-item label="FFmpeg路径">
              <el-input v-model="config.ffmpeg.ffmpeg_path" />
            </el-form-item>
            
            <el-form-item label="FFprobe路径">
              <el-input v-model="config.ffmpeg.ffprobe_path" />
            </el-form-item>
            
            <el-form-item>
              <el-button type="primary" :loading="saving" @click="saveConfig('ffmpeg')">保存</el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

      </el-tabs>
    </el-card>

    <!-- 连接测试对话框 -->
    <el-dialog v-model="testDialogVisible" title="连接测试结果" width="500px">
      <el-result
        :icon="testResults.every(r => r.success) ? 'success' : 'warning'"
        :title="testResults.every(r => r.success) ? '所有连接正常' : '部分连接异常'"
      >
        <el-timeline>
          <el-timeline-item
            v-for="result in testResults"
            :key="result.service"
            :type="result.success ? 'success' : 'danger'"
          >
            <p><strong>{{ result.service === 'database' ? '数据库' : result.service === 'redis' ? 'Redis' : result.service === 'minio' ? 'MinIO' : 'FFmpeg' }}</strong></p>
            <p :class="result.success ? 'success-text' : 'error-text'">{{ result.message }}</p>
          </el-timeline-item>
        </el-timeline>
      </el-result>
      <template #footer>
        <el-button @click="testDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.settings-page {
  max-width: 1000px;
  margin: 0 auto;
}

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

.unit {
  margin-left: 10px;
  color: #909399;
}

.success-text {
  color: #67C23A;
}

.error-text {
  color: #F56C6C;
}

.el-alert p {
  margin: 4px 0;
  line-height: 1.5;
}

/* 数据库配置卡片 */
.db-card {
  cursor: pointer;
  transition: all 0.2s;
  border: 2px solid transparent;
}

.db-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

.db-card-active {
  border-color: #409EFF;
  background-color: #ecf5ff;
}

.db-card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.db-card-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
  flex: 1;
}

.db-card-desc {
  margin: 0;
  font-size: 13px;
  color: #606266;
  line-height: 1.5;
}

.db-card-hint {
  margin: 6px 0 0 0;
  font-size: 12px;
  color: #909399;
}

/* URL 格式参考列表 */
.db-url-examples {
  width: 100%;
}

.db-url-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  margin-bottom: 6px;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.15s;
  border: 1px solid #e4e7ed;
}

.db-url-item:hover {
  background-color: #f5f7fa;
  border-color: #c0c4cc;
}

.db-url-item-active {
  background-color: #ecf5ff;
  border-color: #409EFF;
}

.db-url-code {
  font-size: 13px;
  color: #606266;
  user-select: all;
  word-break: break-all;
}
</style>
